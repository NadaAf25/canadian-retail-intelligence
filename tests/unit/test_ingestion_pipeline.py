"""Tests of the ingestion pipeline against a fake Statistics Canada server.

The fake server runs on localhost, so the tests need no internet connection and
can simulate things the real site rarely does: a new release, a broken file,
a missing table.
"""
from __future__ import annotations

import io
import json
import threading
import zipfile
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests

from src.ingestion import pipeline
from src.ingestion.pipeline import (
    FULL_REFRESH,
    INCREMENTAL,
    latest_version_dir,
    parse_http_date,
    run_pipeline,
)
from src.ingestion.statcan_client import Source, download_file, new_session
from src.ingestion.validation import ValidationError, validate_csv

COLUMNS = 5
LAST_MODIFIED_1 = "Fri, 20 Oct 2026 13:31:00 GMT"
LAST_MODIFIED_2 = "Fri, 20 Nov 2026 13:31:00 GMT"


class FakeStatCan:
    """A tiny HTTP server that serves zip files and counts the requests.

    Besides serving files, it can simulate trouble: answer with an error status
    a few times in a row, or cut the connection in the middle of a download.
    """

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}
        self.gets: Counter[str] = Counter()  # downloads served, complete or cut
        self.attempts: Counter[str] = Counter()  # every GET request, errors included
        self.failures: dict[str, list[int]] = {}  # path -> [status, requests left to fail]
        self.truncations: dict[str, int] = {}  # path -> downloads left to cut
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _respond(self, head: bool) -> None:
                if not head:
                    outer.attempts[self.path] += 1
                    failure = outer.failures.get(self.path)
                    if failure and failure[1] != 0:
                        if failure[1] > 0:
                            failure[1] -= 1
                        self.send_response(failure[0])
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                item = outer.files.get(self.path)
                if item is None:
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                content, last_modified = item
                cut = False
                if not head:
                    outer.gets[self.path] += 1
                    left = outer.truncations.get(self.path, 0)
                    if left != 0:
                        cut = True
                        if left > 0:
                            outer.truncations[self.path] = left - 1
                self.send_response(200)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Last-Modified", last_modified)
                if cut:
                    self.send_header("Connection", "close")
                self.end_headers()
                if not head:
                    self.wfile.write(content[: len(content) // 2] if cut else content)
                    if cut:
                        self.wfile.flush()
                        self.close_connection = True

            def do_HEAD(self) -> None:
                self._respond(head=True)

            def do_GET(self) -> None:
                self._respond(head=False)

            def log_message(self, *args) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def publish(self, product_id: str, content: bytes, last_modified: str) -> None:
        self.files[f"/{product_id}-eng.zip"] = (content, last_modified)

    def fail(self, product_id: str, status: int, times: int) -> None:
        """Answer the next `times` downloads with an error status (-1: forever)."""
        self.failures[f"/{product_id}-eng.zip"] = [status, times]

    def cut(self, product_id: str, times: int) -> None:
        """Cut the connection in the middle of the next `times` downloads (-1: forever)."""
        self.truncations[f"/{product_id}-eng.zip"] = times

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def make_zip(product_id: str, months: int = 12, start_year: int = 2017, columns: int = COLUMNS) -> bytes:
    """Build a zip shaped like a Statistics Canada export."""
    header = ["REF_DATE"] + [f"COL{i}" for i in range(columns - 2)] + ["VALUE"]
    lines = [",".join(f'"{name}"' for name in header)]
    for i in range(months):
        period = f"{start_year + i // 12}-{i % 12 + 1:02d}"
        row = [period] + ["x"] * (columns - 2) + [str(1000 + i)]
        lines.append(",".join(f'"{value}"' for value in row))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(f"{product_id}.csv", "\n".join(lines) + "\n")
        archive.writestr(f"{product_id}_MetaData.csv", '"Cube Title"\n"Test"\n')
    return buffer.getvalue()


def make_source(server: FakeStatCan, name: str = "retail", product_id: str = "20100056", **kwargs) -> Source:
    values = dict(
        name=name,
        table_id="20-10-0056-01",
        product_id=product_id,
        title="test table",
        expected_columns=COLUMNS,
        min_rows=10,
        url=f"{server.base_url}/{product_id}-eng.zip",
    )
    values.update(kwargs)
    return Source(**values)


@pytest.fixture
def server():
    fake = FakeStatCan()
    yield fake
    fake.close()


@pytest.fixture
def env(tmp_path):
    return {
        "bronze_dir": tmp_path / "bronze",
        "audit_path": tmp_path / "logs" / "audit_log.jsonl",
    }


def run(sources, env, mode=INCREMENTAL):
    with new_session() as session:
        return run_pipeline(sources, session, mode=mode, retries=1, backoff=0, **env)


def read_audit(env):
    lines = env["audit_path"].read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def read_manifest(env):
    return json.loads((env["bronze_dir"] / "manifest.json").read_text(encoding="utf-8"))


def version_dirs(env, product_id="20100056"):
    folder = env["bronze_dir"] / product_id
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# --- first download -------------------------------------------------------------


def test_first_run_downloads_validates_and_records(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)

    (result,) = run([make_source(server)], env)

    assert result.status == "downloaded"
    folder = env["bronze_dir"] / "20100056" / result.version_id
    assert result.version_id.startswith("2026-10-20_")
    for name in ("20100056-eng.zip", "20100056.csv", "20100056_MetaData.csv", "meta.json"):
        assert (folder / name).is_file()

    entry = read_manifest(env)["sources"]["20100056"]
    assert entry["version_id"] == result.version_id
    assert entry["rows"] == 12
    assert (entry["first_period"], entry["last_period"]) == ("2017-01", "2017-12")
    assert latest_version_dir("20100056", env["bronze_dir"]) == folder

    (record,) = read_audit(env)
    assert record["status"] == "downloaded"
    assert record["mode"] == INCREMENTAL
    assert record["version_id"] == result.version_id


def test_staging_folder_is_cleaned_up(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    run([make_source(server)], env)
    assert not (env["bronze_dir"] / "_staging" / "20100056").exists()


# --- incremental and full refresh -----------------------------------------------


def test_unchanged_file_is_not_downloaded_again(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    source = make_source(server)
    run([source], env)

    (second,) = run([source], env)

    assert second.status == "skipped_unchanged"
    assert server.gets["/20100056-eng.zip"] == 1
    assert [r["status"] for r in read_audit(env)] == ["downloaded", "skipped_unchanged"]


def test_full_refresh_downloads_again_without_duplicating_the_version(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    source = make_source(server)
    run([source], env)

    (second,) = run([source], env, mode=FULL_REFRESH)

    assert second.status == "downloaded"
    assert server.gets["/20100056-eng.zip"] == 2
    assert len(version_dirs(env)) == 1
    assert read_audit(env)[-1]["mode"] == FULL_REFRESH


def test_new_release_is_stored_next_to_the_old_one(server, env):
    server.publish("20100056", make_zip("20100056", months=12), LAST_MODIFIED_1)
    source = make_source(server)
    (first,) = run([source], env)

    server.publish("20100056", make_zip("20100056", months=14), LAST_MODIFIED_2)
    (second,) = run([source], env)

    assert second.status == "downloaded"
    assert second.version_id != first.version_id
    assert len(version_dirs(env)) == 2
    assert read_manifest(env)["sources"]["20100056"]["version_id"] == second.version_id
    assert (env["bronze_dir"] / "20100056" / first.version_id / "20100056.csv").is_file()


# --- rejected files -------------------------------------------------------------


def test_file_with_too_few_rows_is_rejected(server, env):
    server.publish("20100056", make_zip("20100056", months=5), LAST_MODIFIED_1)

    (result,) = run([make_source(server, min_rows=10)], env)

    assert result.status == "failed"
    assert "only 5 rows" in result.message
    assert version_dirs(env) == []
    assert not (env["bronze_dir"] / "manifest.json").exists()
    assert not (env["bronze_dir"] / "_staging" / "20100056").exists()


def test_file_with_wrong_column_count_is_rejected(server, env):
    server.publish("20100056", make_zip("20100056", columns=6), LAST_MODIFIED_1)

    (result,) = run([make_source(server)], env)

    assert result.status == "failed"
    assert "expected 5 columns, found 6" in result.message


def test_zip_without_the_expected_csv_is_rejected(server, env):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("other.csv", "a,b\n1,2\n")
    server.publish("20100056", buffer.getvalue(), LAST_MODIFIED_1)

    (result,) = run([make_source(server)], env)

    assert result.status == "failed"
    assert "missing" in result.message


def test_new_version_with_an_older_last_period_is_rejected(server, env):
    server.publish("20100056", make_zip("20100056", months=12), LAST_MODIFIED_1)
    source = make_source(server, min_rows=5)
    (first,) = run([source], env)

    server.publish("20100056", make_zip("20100056", months=6), LAST_MODIFIED_2)
    (second,) = run([source], env)

    assert second.status == "failed"
    assert "older than the accepted version" in second.message
    assert read_manifest(env)["sources"]["20100056"]["version_id"] == first.version_id
    assert len(version_dirs(env)) == 1


def test_missing_table_does_not_stop_the_others(server, env):
    server.publish("20100067", make_zip("20100067"), LAST_MODIFIED_1)
    sources = [
        make_source(server, name="missing", product_id="20100056"),  # nothing published: 404
        make_source(server, name="price_volume", product_id="20100067", table_id="20-10-0067-01"),
    ]

    results = run(sources, env)

    assert [r.status for r in results] == ["failed", "downloaded"]
    assert "404" in results[0].message
    assert [r["status"] for r in read_audit(env)] == ["failed", "downloaded"]
    assert len({r["run_id"] for r in read_audit(env)}) == 1


# --- download client: retries and integrity checks -------------------------------


def url_of(server: FakeStatCan, product_id: str = "20100056") -> str:
    return f"{server.base_url}/{product_id}-eng.zip"


def corrupted_zip() -> bytes:
    """A zip of the right shape whose content no longer matches its checksum."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr("data.csv", "hello world, this is some data")
    raw = bytearray(buffer.getvalue())
    raw[raw.index(b"hello world")] ^= 0xFF
    return bytes(raw)


def test_client_retries_after_server_errors_then_succeeds(server, tmp_path):
    content = make_zip("20100056")
    server.publish("20100056", content, LAST_MODIFIED_1)
    server.fail("20100056", status=503, times=2)
    dest = tmp_path / "out" / "file.zip"

    with new_session() as session:
        download_file(url_of(server), dest, session, expected_size=len(content), retries=3, backoff=0)

    assert dest.read_bytes() == content
    assert server.attempts["/20100056-eng.zip"] == 3
    assert not dest.with_name("file.zip.part").exists()


def test_client_gives_up_after_the_last_retry(server, tmp_path):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    server.fail("20100056", status=503, times=-1)
    dest = tmp_path / "file.zip"

    with new_session() as session, pytest.raises(requests.HTTPError):
        download_file(url_of(server), dest, session, retries=2, backoff=0)

    assert server.attempts["/20100056-eng.zip"] == 2
    assert not dest.exists()
    assert not dest.with_name("file.zip.part").exists()


def test_client_does_not_retry_a_missing_file(server, tmp_path):
    with new_session() as session, pytest.raises(requests.HTTPError):
        download_file(url_of(server), tmp_path / "file.zip", session, retries=3, backoff=0)

    assert server.attempts["/20100056-eng.zip"] == 1


def test_client_retries_a_download_cut_in_the_middle(server, tmp_path):
    content = make_zip("20100056")
    server.publish("20100056", content, LAST_MODIFIED_1)
    server.cut("20100056", times=1)
    dest = tmp_path / "file.zip"

    with new_session() as session:
        download_file(url_of(server), dest, session, expected_size=len(content), retries=3, backoff=0)

    assert dest.read_bytes() == content
    assert server.attempts["/20100056-eng.zip"] == 2
    assert not dest.with_name("file.zip.part").exists()


def test_client_never_keeps_a_file_that_is_always_cut(server, tmp_path):
    content = make_zip("20100056")
    server.publish("20100056", content, LAST_MODIFIED_1)
    server.cut("20100056", times=-1)
    dest = tmp_path / "file.zip"

    with new_session() as session, pytest.raises((requests.RequestException, OSError)):
        download_file(url_of(server), dest, session, expected_size=len(content), retries=2, backoff=0)

    assert not dest.exists()
    assert not dest.with_name("file.zip.part").exists()


def test_client_rejects_and_retries_a_corrupted_zip(server, tmp_path):
    content = corrupted_zip()
    server.publish("20100056", content, LAST_MODIFIED_1)
    dest = tmp_path / "file.zip"

    with new_session() as session, pytest.raises(zipfile.BadZipFile):
        download_file(url_of(server), dest, session, expected_size=len(content), retries=2, backoff=0)

    assert server.attempts["/20100056-eng.zip"] == 2
    assert not dest.exists()


def test_client_replaces_a_stale_part_file_left_by_a_crash(server, tmp_path):
    content = make_zip("20100056")
    server.publish("20100056", content, LAST_MODIFIED_1)
    dest = tmp_path / "file.zip"
    stale = dest.with_name("file.zip.part")
    stale.write_bytes(b"half a file from a previous crash")

    with new_session() as session:
        download_file(url_of(server), dest, session, expected_size=len(content), retries=1, backoff=0)

    assert dest.read_bytes() == content
    assert not stale.exists()


# --- recovery after an interruption ---------------------------------------------


def test_run_stopped_before_the_manifest_update_recovers(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    source = make_source(server)
    (first,) = run([source], env)
    (env["bronze_dir"] / "manifest.json").unlink()  # a crash right after the files were stored

    (second,) = run([source], env)

    assert second.status == "downloaded"
    assert second.version_id == first.version_id
    assert version_dirs(env) == [first.version_id]
    assert read_manifest(env)["sources"]["20100056"]["version_id"] == first.version_id


def test_leftovers_of_a_crashed_run_are_cleaned_up(server, env):
    leftover = env["bronze_dir"] / "_staging" / "20100056"
    leftover.mkdir(parents=True)
    (leftover / "20100056-eng.zip.part").write_bytes(b"half a file")
    (leftover / "20100056.csv").write_text("garbage", encoding="utf-8")
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)

    (result,) = run([make_source(server)], env)

    assert result.status == "downloaded"
    assert not leftover.exists()
    assert version_dirs(env) == [result.version_id]


def test_interrupted_download_keeps_earlier_progress_and_next_run_completes(server, env):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    server.publish("20100067", make_zip("20100067"), LAST_MODIFIED_1)
    server.cut("20100067", times=-1)
    sources = [
        make_source(server),
        make_source(server, name="price", product_id="20100067", table_id="20-10-0067-01"),
    ]

    results = run(sources, env)

    assert [r.status for r in results] == ["downloaded", "failed"]
    assert set(read_manifest(env)["sources"]) == {"20100056"}
    assert version_dirs(env, "20100067") == []

    server.truncations.clear()  # the connection works again
    results = run(sources, env)

    assert [r.status for r in results] == ["skipped_unchanged", "downloaded"]
    assert set(read_manifest(env)["sources"]) == {"20100056", "20100067"}


# --- command line ---------------------------------------------------------------


def test_command_line_exit_code(server, tmp_path, monkeypatch):
    server.publish("20100056", make_zip("20100056"), LAST_MODIFIED_1)
    good = make_source(server)
    bad = make_source(server, name="missing", product_id="20100067")
    monkeypatch.setattr(pipeline, "BRONZE_DIR", tmp_path / "bronze")
    monkeypatch.setattr(pipeline, "LOG_DIR", tmp_path / "logs")

    monkeypatch.setattr(pipeline, "load_sources", lambda: [good])
    assert pipeline.main([]) == 0

    monkeypatch.setattr(pipeline, "load_sources", lambda: [good, bad])
    assert pipeline.main(["--full-refresh"]) == 1
    assert pipeline.main(["--source", "retail"]) == 0


# --- helpers --------------------------------------------------------------------


def test_parse_http_date():
    parsed = parse_http_date("Fri, 20 Nov 2026 13:31:00 GMT")
    assert (parsed.year, parsed.month, parsed.day, parsed.hour) == (2026, 11, 20, 13)
    assert parse_http_date(None) is None
    assert parse_http_date("not a date") is None


def test_latest_version_dir_without_ingestion(tmp_path):
    with pytest.raises(FileNotFoundError):
        latest_version_dir("20100056", tmp_path)


def test_validate_csv_rejects_a_french_export(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text('"PÉRIODE DE RÉFÉRENCE";"GÉO";"VALEUR"\n', encoding="utf-8")
    with pytest.raises(ValidationError, match="expected 5 columns"):
        validate_csv(path, expected_columns=5, min_rows=1)

    path.write_text('"PÉRIODE","GÉO","A","B","VALEUR"\n"2017-01","x","x","x","1"\n', encoding="utf-8")
    with pytest.raises(ValidationError, match="English export"):
        validate_csv(path, expected_columns=5, min_rows=1)
