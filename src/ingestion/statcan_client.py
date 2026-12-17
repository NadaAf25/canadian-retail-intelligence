"""Download full-table CSV files from Statistics Canada.

Reads the table definitions from config/sources.yaml, asks the server for the
file's size and last-modified date, then downloads the zip with retries and
integrity checks (size and zip structure).
"""
from __future__ import annotations

import logging
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import requests
import yaml

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "sources.yaml"
USER_AGENT = "canadian-retail-intelligence/0.1 (portfolio project)"


@dataclass(frozen=True)
class Source:
    """One Statistics Canada table, as described in config/sources.yaml."""

    name: str
    table_id: str
    product_id: str
    title: str
    expected_columns: int
    min_rows: int
    url: str


@dataclass(frozen=True)
class RemoteFile:
    """What the server says about a file, before downloading it."""

    url: str
    last_modified: str | None
    size: int | None


def load_sources(path: Path = CONFIG_PATH) -> list[Source]:
    """Read config/sources.yaml and build the download URL of each table."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    base_url = config["base_url"].rstrip("/")
    language = config["language"]
    return [
        Source(
            name=name,
            table_id=item["table_id"],
            product_id=item["product_id"],
            title=item["title"],
            expected_columns=item["expected_columns"],
            min_rows=item["min_rows"],
            url=f"{base_url}/{item['product_id']}-{language}.zip",
        )
        for name, item in config["sources"].items()
    ]


def new_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    return session


def get_remote_info(url: str, session: requests.Session, timeout: int = 30) -> RemoteFile:
    """Ask the server for size and last-modified date without downloading."""
    response = session.head(url, timeout=timeout, allow_redirects=True)
    response.raise_for_status()
    length = response.headers.get("Content-Length")
    return RemoteFile(
        url=url,
        last_modified=response.headers.get("Last-Modified"),
        size=int(length) if length else None,
    )


def _is_retryable(exc: Exception) -> bool:
    """Network problems and server errors are retried; client errors (404) are not."""
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        status = exc.response.status_code
        return status >= 500 or status == 429
    return True


def download_file(
    url: str,
    dest: Path,
    session: requests.Session,
    expected_size: int | None = None,
    retries: int = 3,
    backoff: float = 2.0,
    timeout: int = 60,
) -> Path:
    """Download a zip to `dest`, retrying on failure and checking integrity.

    The file is written to `<dest>.part` and renamed only when complete, so an
    interrupted download never leaves a half-written file under the final name.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")

    for attempt in range(1, retries + 1):
        try:
            with session.get(url, stream=True, timeout=timeout) as response:
                response.raise_for_status()
                with part.open("wb") as handle:
                    for chunk in response.iter_content(chunk_size=1 << 16):
                        handle.write(chunk)

            size = part.stat().st_size
            if expected_size is not None and size != expected_size:
                raise OSError(f"incomplete download: {size} bytes, expected {expected_size}")
            with zipfile.ZipFile(part) as archive:
                bad_member = archive.testzip()
            if bad_member is not None:
                raise zipfile.BadZipFile(f"corrupted member in zip: {bad_member}")

            part.replace(dest)
            return dest

        except (requests.RequestException, OSError, zipfile.BadZipFile) as exc:
            part.unlink(missing_ok=True)
            if attempt == retries or not _is_retryable(exc):
                logger.error("Download failed (%s): %s", url, exc)
                raise
            wait = backoff * 2 ** (attempt - 1)
            logger.warning(
                "Attempt %d/%d failed (%s). Retrying in %.0f s", attempt, retries, exc, wait
            )
            time.sleep(wait)

    raise RuntimeError("unreachable")


def main() -> None:
    """Smoke test: show what the server offers and download each zip to a scratch folder."""
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_dir / "ingestion.log", encoding="utf-8")],
    )

    out_dir = PROJECT_ROOT / "data" / "bronze" / "_downloads"
    with new_session() as session:
        for source in load_sources():
            info = get_remote_info(source.url, session)
            logger.info(
                "%s: %s bytes, last modified %s", source.table_id, info.size, info.last_modified
            )
            dest = out_dir / f"{source.product_id}.zip"
            download_file(source.url, dest, session, expected_size=info.size)
            logger.info("Saved %s (%d bytes)", dest.name, dest.stat().st_size)


if __name__ == "__main__":
    main()
