"""Validation of a downloaded Statistics Canada CSV file.

A file is accepted only if its structure matches what config/sources.yaml expects.
Nothing here changes the data: the checks only decide whether a download can be
trusted before it becomes the new version in the Bronze layer.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

PERIOD_PATTERN = re.compile(r"^\d{4}-\d{2}$")


class ValidationError(Exception):
    """The downloaded file does not look like the table we expect."""


@dataclass(frozen=True)
class CsvProfile:
    """Facts measured on a validated file, stored in the manifest."""

    rows: int
    columns: int
    first_period: str
    last_period: str
    periods: int


def validate_csv(
    path: Path,
    expected_columns: int,
    min_rows: int,
    previous_last_period: str | None = None,
) -> CsvProfile:
    """Check a CSV file and return its profile, or raise ValidationError.

    Checks: header size and first columns (English export), every row has the
    header's width, at least `min_rows` rows, reference periods look like
    YYYY-MM, and the latest period did not go backwards compared with the
    previously accepted version.
    """
    periods: set[str] = set()
    rows = 0
    ragged = 0

    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header:
            raise ValidationError("CSV file is empty")
        if len(header) != expected_columns:
            raise ValidationError(
                f"expected {expected_columns} columns, found {len(header)}"
            )
        if header[0] != "REF_DATE" or "VALUE" not in header:
            raise ValidationError(
                f"unexpected header {header[:3]}: the English export is expected"
            )
        for row in reader:
            if not row:
                continue
            rows += 1
            if len(row) != len(header):
                ragged += 1
            periods.add(row[0])

    if ragged:
        raise ValidationError(f"{ragged} rows do not have {len(header)} columns")
    if rows == 0:
        raise ValidationError("CSV file has a header but no data rows")
    if rows < min_rows:
        raise ValidationError(f"only {rows} rows, expected at least {min_rows}")

    invalid = sorted(p for p in periods if not PERIOD_PATTERN.match(p))
    if invalid:
        raise ValidationError(f"invalid reference periods, for example {invalid[:3]}")

    first, last = min(periods), max(periods)
    if previous_last_period and last < previous_last_period:
        raise ValidationError(
            f"latest period {last} is older than the accepted version ({previous_last_period})"
        )

    return CsvProfile(
        rows=rows,
        columns=len(header),
        first_period=first,
        last_period=last,
        periods=len(periods),
    )
