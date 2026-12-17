"""Check that Python can connect to the project PostgreSQL database."""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

load_dotenv()

url = URL.create(
    "postgresql+psycopg",
    username=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.environ["POSTGRES_HOST"],
    port=int(os.environ["POSTGRES_PORT"]),
    database=os.environ["POSTGRES_DB"],
)

engine = create_engine(url)
with engine.connect() as conn:
    user, db, version = conn.execute(
        text("SELECT current_user, current_database(), version()")
    ).one()

print(f"Connected as {user} to {db}")
print(version)
