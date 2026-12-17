"""Ingestion pipeline: download, validate, version and record the source tables.

For each table in config/sources.yaml:

1. Ask the server for the file's last-modified date and size (no download).
2. Incremental mode: if both match the version already accepted, skip it.
   Full-refresh mode: download anyway.
3. Download the zip, extract the data and metadata CSV files, validate them.
4. Store them under data/bronze/<product_id>/<version_id>/, never overwriting
   an older version. The version id is the release date plus a short hash of
   the zip, so identical content always maps to the same version.
5. Update the manifest and append a line to the audit log.

A table that fails never replaces the last accepted version, and one failing
table does not stop the others.

Usage:
    python -m src.ingestion.pipeline                 # incremental
    python -m src.ingestion.pipeline --full-refresh  # download everything again
    python -m src.ingestion.pipeline --source retail_sales
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import sys
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

from src.ingestion.manifest import append_audit, load_manifest, save_manifest
from src.ingestion.statcan_client import (
    PROJECT_ROOT,
    RemoteFile,
    Source,
    download_file,
    get_remote_info,
    load_sources,
    new_session,
)
from src.ingestion.validation import ValidationError, validate_csv

logger = logging.getLogger(__name__)

BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
LOG_DIR = PROJECT_ROOT / "logs"
MANIFEST_NAME = "manifest.json"
AUDIT_NAME = "audit_log.jsonl"
STAGING_NAME = "_staging"

INCREMENTAL = "incremental"
FULL_REFRESH = "full_refresh"

EXPECTED_ERRORS = (requests.RequestException, OSError, zipfile.BadZipFile, ValidationError)


@dataclass
class SourceResult:
    """Outcome of one table in one run."""

    source: str
    table_id: str
    status: str  # "downloaded", "skipped_unchanged" or "failed"
    version_id: str | None = None
    message: str = ""
    details: dict = field(default_factory=dict)
    entry: dict | None = None  # new manifest entry, when a version was accepted


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_http_date(value: str | None) -> datetime | None:
    """Parse a Last-Modified header into a UTC datetime, or None if unusable."""
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_unchanged(entry: dict | None, remote: RemoteFile, bronze_dir: Path, product_id: str) -> bool:
    """True when the server still offers the version we already accepted."""
    if not entry or remote.last_modified is None or remote.size is None:
        return False
    if entry.get("last_modified") != remote.last_modified or entry.get("size") != remote.size:
        return False
    return (bronze_dir / entry["path"] / f"{product_id}.csv").is_file()


def extract_members(zip_path: Path, product_id: str, dest_dir: Path) -> None:
    """Extract only the two expected files, under names we choose ourselves."""
    wanted = [f"{product_id}.csv", f"{product_id}_MetaData.csv"]
    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        missing = [name for name in wanted if name not in names]
        if missing:
            raise ValidationError(f"zip is missing {', '.join(missing)}")
        for name in wanted:
            with archive.open(name) as source, (dest_dir / name).open("wb") as target:
                shutil.copyfileobj(source, target)


def ingest_source(
    source: Source,
    session: requests.Session,
    bronze_dir: Path,
    manifest: dict,
    mode: str,
    retries: int,
    backoff: float,
) -> SourceResult:
    """Ingest one table. Raises one of EXPECTED_ERRORS when something goes wrong."""
    entry = manifest["sources"].get(source.product_id)
    remote = get_remote_info(source.url, session)

    if mode == INCREMENTAL and is_unchanged(entry, remote, bronze_dir, source.product_id):
        logger.info("%s: unchanged since last download, skipped", source.table_id)
        return SourceResult(
            source=source.name,
            table_id=source.table_id,
            status="skipped_unchanged",
            version_id=entry["version_id"],
            message="server file unchanged (same last-modified date and size)",
            details={"last_modified": remote.last_modified, "size": remote.size},
        )

    staging = bronze_dir / STAGING_NAME / source.product_id
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        zip_name = Path(urlparse(source.url).path).name
        zip_path = download_file(
            source.url,
            staging / zip_name,
            session,
            expected_size=remote.size,
            retries=retries,
            backoff=backoff,
        )
        digest = sha256_of(zip_path)
        extract_members(zip_path, source.product_id, staging)
        profile = validate_csv(
            staging / f"{source.product_id}.csv",
            expected_columns=source.expected_columns,
            min_rows=source.min_rows,
            previous_last_period=entry.get("last_period") if entry else None,
        )

        release = parse_http_date(remote.last_modified) or utc_now()
        version_id = f"{release:%Y-%m-%d}_{digest[:8]}"
        final_dir = bronze_dir / source.product_id / version_id
        downloaded_at = utc_now().isoformat(timespec="seconds")
        new_entry = {
            "version_id": version_id,
            "path": f"{source.product_id}/{version_id}",
            "last_modified": remote.last_modified,
            "size": zip_path.stat().st_size,
            "sha256": digest,
            "downloaded_at": downloaded_at,
            "rows": profile.rows,
            "columns": profile.columns,
            "first_period": profile.first_period,
            "last_period": profile.last_period,
            "periods": profile.periods,
        }

        if final_dir.exists():
            logger.info("%s: version %s already stored, kept as is", source.table_id, version_id)
        else:
            (staging / "meta.json").write_text(
                json.dumps({"source_url": source.url, **new_entry}, indent=2, sort_keys=True),
                encoding="utf-8",
            )
            final_dir.parent.mkdir(parents=True, exist_ok=True)
            staging.replace(final_dir)
            logger.info(
                "%s: stored version %s (%d rows, %s to %s)",
                source.table_id,
                version_id,
                profile.rows,
                profile.first_period,
                profile.last_period,
            )
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    return SourceResult(
        source=source.name,
        table_id=source.table_id,
        status="downloaded",
        version_id=version_id,
        message=f"{profile.rows} rows, periods {profile.first_period} to {profile.last_period}",
        details=new_entry,
        entry=new_entry,
    )


def run_pipeline(
    sources: list[Source],
    session: requests.Session,
    bronze_dir: Path = BRONZE_DIR,
    audit_path: Path | None = None,
    mode: str = INCREMENTAL,
    retries: int = 3,
    backoff: float = 2.0,
) -> list[SourceResult]:
    """Run the ingestion for every source and return one result per source."""
    audit_path = audit_path or LOG_DIR / AUDIT_NAME
    manifest_path = bronze_dir / MANIFEST_NAME
    manifest = load_manifest(manifest_path)
    run_id = uuid.uuid4().hex[:8]
    results: list[SourceResult] = []

    for source in sources:
        started = utc_now()
        clock = time.monotonic()
        try:
            result = ingest_source(source, session, bronze_dir, manifest, mode, retries, backoff)
        except EXPECTED_ERRORS as exc:
            logger.error("%s: failed (%s)", source.table_id, exc)
            result = SourceResult(
                source=source.name, table_id=source.table_id, status="failed", message=str(exc)
            )

        if result.entry is not None:
            manifest["sources"][source.product_id] = result.entry
            save_manifest(manifest_path, manifest)

        append_audit(
            audit_path,
            {
                "run_id": run_id,
                "started_at": started.isoformat(timespec="seconds"),
                "duration_seconds": round(time.monotonic() - clock, 2),
                "mode": mode,
                "source": source.name,
                "table_id": source.table_id,
                "product_id": source.product_id,
                "status": result.status,
                "version_id": result.version_id,
                "message": result.message,
                "details": result.details,
            },
        )
        results.append(result)

    return results


def latest_version_dir(product_id: str, bronze_dir: Path = BRONZE_DIR) -> Path:
    """Folder of the latest accepted version of a table (used by the Silver layer)."""
    manifest = load_manifest(bronze_dir / MANIFEST_NAME)
    entry = manifest["sources"].get(product_id)
    if entry is None:
        raise FileNotFoundError(f"No ingested version of {product_id}: run the pipeline first")
    return bronze_dir / entry["path"]


def configure_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "ingestion.log", encoding="utf-8"),
        ],
    )


def main(argv: list[str] | None = None) -> int:
    sources = load_sources()
    parser = argparse.ArgumentParser(description="Download and version the Statistics Canada tables.")
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="download every table again, even if the server file is unchanged",
    )
    parser.add_argument(
        "--source",
        choices=[source.name for source in sources],
        help="process only this table",
    )
    args = parser.parse_args(argv)

    configure_logging(LOG_DIR)
    selected = [s for s in sources if args.source in (None, s.name)]
    mode = FULL_REFRESH if args.full_refresh else INCREMENTAL

    with new_session() as session:
        results = run_pipeline(
            selected,
            session,
            bronze_dir=BRONZE_DIR,
            audit_path=LOG_DIR / AUDIT_NAME,
            mode=mode,
        )

    for result in results:
        logger.info("%s: %s. %s", result.table_id, result.status, result.message)
    return 1 if any(result.status == "failed" for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
