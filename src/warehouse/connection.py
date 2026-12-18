"""Database connection for the project PostgreSQL warehouse.

Settings come from the environment (a .env file at the project root, never committed).
"""
from __future__ import annotations

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

REQUIRED = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB")


def get_engine() -> Engine:
    """Build a SQLAlchemy engine from POSTGRES_* environment variables."""
    load_dotenv()
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ["POSTGRES_PORT"]),
        database=os.environ["POSTGRES_DB"],
    )
    return create_engine(url)


def main() -> None:
    """Connectivity check: python -m src.warehouse.connection"""
    from sqlalchemy import text

    with get_engine().connect() as conn:
        user, db, version = conn.execute(
            text("SELECT current_user, current_database(), version()")
        ).one()
    print(f"Connected as {user} to {db}")
    print(version)


if __name__ == "__main__":
    main()
