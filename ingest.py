from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg2
from dotenv import load_dotenv

LOGGER = logging.getLogger(__name__)
DEFAULT_INPUT = Path(__file__).resolve().parent / "data" / "weather.json"

INSERT_SQL = """
INSERT INTO weather_readings (
    fetched_at, source, latitude, longitude, timezone,
    temperature_c, humidity_percent, wind_kmh, raw
)
SELECT %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb
WHERE NOT EXISTS (
    SELECT 1 FROM weather_readings WHERE fetched_at = %s
)
RETURNING id
"""


class IngestError(RuntimeError):
    pass


def load_record(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IngestError(f"cannot read weather payload: {exc}") from exc
    for key in ("fetched_at", "source", "data"):
        if key not in payload:
            raise IngestError(f"missing key in payload: {key}")
    current = payload["data"].get("current")
    if not isinstance(current, dict):
        raise IngestError("missing current weather section")
    try:
        datetime.fromisoformat(payload["fetched_at"])
    except (TypeError, ValueError) as exc:
        raise IngestError(f"invalid fetched_at timestamp: {exc}") from exc
    return payload


def connection_params() -> dict[str, Any]:
    load_dotenv()
    return {
        "dbname": os.getenv("POSTGRES_DB", "weather"),
        "user": os.getenv("POSTGRES_USER", "weather"),
        "password": os.getenv("POSTGRES_PASSWORD", ""),
        "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "connect_timeout": 10,
    }


def insert_record(payload: dict[str, Any], connection: Any) -> int | None:
    fetched_at = datetime.fromisoformat(payload["fetched_at"])
    current = payload["data"]["current"]
    values = (
        fetched_at,
        payload["source"],
        payload["data"].get("latitude"),
        payload["data"].get("longitude"),
        payload["data"].get("timezone"),
        current.get("temperature_2m"),
        current.get("relative_humidity_2m"),
        current.get("wind_speed_10m"),
        json.dumps(payload["data"]),
        fetched_at,
    )
    with connection:
        with connection.cursor() as cursor:
            cursor.execute(INSERT_SQL, values)
            row = cursor.fetchone()
    return row[0] if row else None


def ingest(path: Path = DEFAULT_INPUT) -> int | None:
    payload = load_record(path)
    connection = psycopg2.connect(**connection_params())
    try:
        return insert_record(payload, connection)
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ingest", description="Ingest weather payload into Postgres.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        row_id = ingest(args.input)
    except (IngestError, psycopg2.Error, ValueError, OSError) as exc:
        LOGGER.error("ingest failed: %s", exc)
        return 1
    if row_id is None:
        LOGGER.info("reading already ingested; no new row inserted")
    else:
        LOGGER.info("inserted weather_readings row id=%s", row_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
