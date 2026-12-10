from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

LOGGER = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_FIELDS = "temperature_2m,relative_humidity_2m,wind_speed_10m"
REQUIRED_FIELDS = ("temperature_2m", "relative_humidity_2m", "wind_speed_10m")
DEFAULT_LATITUDE = 40.7128
DEFAULT_LONGITUDE = -74.0060
DEFAULT_TIMEZONE = "America/New_York"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "data" / "weather.json"


class WeatherRequestError(RuntimeError):
    pass


@dataclass(frozen=True)
class RequestConfig:
    latitude: float
    longitude: float
    timezone: str
    timeout: float
    retries: int
    backoff_factor: float
    output: Path

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90:
            raise ValueError(f"latitude out of range: {self.latitude}")
        if not -180 <= self.longitude <= 180:
            raise ValueError(f"longitude out of range: {self.longitude}")
        if self.timeout <= 0:
            raise ValueError(f"timeout must be positive: {self.timeout}")
        if self.retries < 1:
            raise ValueError(f"retries must be at least 1: {self.retries}")
        if self.backoff_factor < 0:
            raise ValueError(f"backoff factor must be non-negative: {self.backoff_factor}")


def default_config() -> RequestConfig:
    return RequestConfig(
        latitude=float(os.getenv("WEATHER_LATITUDE", str(DEFAULT_LATITUDE))),
        longitude=float(os.getenv("WEATHER_LONGITUDE", str(DEFAULT_LONGITUDE))),
        timezone=os.getenv("WEATHER_TIMEZONE", DEFAULT_TIMEZONE),
        timeout=float(os.getenv("WEATHER_TIMEOUT", "15")),
        retries=int(os.getenv("WEATHER_RETRIES", "3")),
        backoff_factor=float(os.getenv("WEATHER_BACKOFF_FACTOR", "0.5")),
        output=Path(os.getenv("WEATHER_OUTPUT", str(DEFAULT_OUTPUT))),
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    defaults = default_config()
    parser = argparse.ArgumentParser(prog="api_request", description="Fetch current weather data.")
    parser.add_argument("--latitude", type=float, default=defaults.latitude)
    parser.add_argument("--longitude", type=float, default=defaults.longitude)
    parser.add_argument("--timezone", default=defaults.timezone)
    parser.add_argument("--timeout", type=float, default=defaults.timeout)
    parser.add_argument("--retries", type=int, default=defaults.retries)
    parser.add_argument("--backoff-factor", type=float, default=defaults.backoff_factor)
    parser.add_argument("--output", type=Path, default=defaults.output)
    return parser.parse_args(argv)


def validate_payload(payload: dict[str, Any]) -> None:
    current = payload.get("current")
    if not isinstance(current, dict):
        raise WeatherRequestError("missing current weather section")
    for field in REQUIRED_FIELDS:
        if field not in current:
            raise WeatherRequestError(f"missing field in response: {field}")


def request_payload(config: RequestConfig) -> dict[str, Any]:
    params = {
        "latitude": config.latitude,
        "longitude": config.longitude,
        "timezone": config.timezone,
        "current": CURRENT_FIELDS,
    }
    last_error: Exception | None = None
    with requests.Session() as session:
        for attempt in range(1, config.retries + 1):
            try:
                response = session.get(API_URL, params=params, timeout=config.timeout)
                response.raise_for_status()
                payload = response.json()
                validate_payload(payload)
                return payload
            except (requests.RequestException, ValueError, WeatherRequestError) as exc:
                last_error = exc
                LOGGER.warning("weather request attempt %d/%d failed: %s", attempt, config.retries, exc)
                if attempt < config.retries:
                    time.sleep(config.backoff_factor * (2 ** (attempt - 1)))
    raise WeatherRequestError(f"weather request failed after {config.retries} attempts") from last_error


def write_payload(payload: dict[str, Any], output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": API_URL,
        "data": payload,
    }
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=output.parent,
            prefix=f".{output.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            json.dump(record, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        temp_path.replace(output)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    return output


def fetch_data(config: RequestConfig | None = None, **overrides: Any) -> dict[str, Any]:
    active = config or default_config()
    if overrides:
        active = replace(active, **overrides)
    payload = request_payload(active)
    write_payload(payload, active.output)
    LOGGER.info("weather data written to %s", active.output)
    return payload


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    config = replace(default_config(), **vars(parse_args(argv)))
    try:
        payload = fetch_data(config)
    except (WeatherRequestError, ValueError, OSError) as exc:
        LOGGER.error("api request stage failed: %s", exc)
        return 1
    current = payload["current"]
    LOGGER.info(
        "temperature=%s humidity=%s wind=%s",
        current["temperature_2m"],
        current["relative_humidity_2m"],
        current["wind_speed_10m"],
    )
    print("API RESPONSE RECEIVED SUCCESSFULLY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
