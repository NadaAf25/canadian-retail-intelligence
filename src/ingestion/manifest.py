"""Bookkeeping for the ingestion pipeline.

Two small files record what happened:

- the manifest (data/bronze/manifest.json) holds the current state: for each
  table, which version is the latest accepted one. It is rewritten atomically.
- the audit log (logs/audit_log.jsonl) is append-only: one JSON line per table
  and per run, whatever the outcome.
"""
from __future__ import annotations

import json
from pathlib import Path


def load_manifest(path: Path) -> dict:
    """Read the manifest, or return an empty one on the first run."""
    if not path.exists():
        return {"sources": {}}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.setdefault("sources", {})
    return manifest


def save_manifest(path: Path, manifest: dict) -> None:
    """Write the manifest through a temporary file so it is never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def append_audit(path: Path, record: dict) -> None:
    """Add one line to the audit log."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
