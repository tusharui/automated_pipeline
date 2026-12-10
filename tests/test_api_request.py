import json
import logging
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from api_request import (
    WeatherRequestError,
    default_config,
    fetch_data,
    request_payload,
    validate_payload,
)


def setUpModule():
    logging.disable(logging.CRITICAL)


def tearDownModule():
    logging.disable(logging.NOTSET)


def valid_payload():
    return {
        "current": {
            "temperature_2m": 3.0,
            "relative_humidity_2m": 73,
            "wind_speed_10m": 5.4,
        }
    }


class ApiRequestTests(unittest.TestCase):
    def test_rejects_incomplete_response(self):
        with self.assertRaises(WeatherRequestError):
            validate_payload({"current": {"temperature_2m": 3.0}})

    def test_retries_then_succeeds(self):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = valid_payload()

        with patch("api_request.requests.Session") as session_class, patch("api_request.time.sleep"):
            session = session_class.return_value.__enter__.return_value
            session.get.side_effect = [requests.ConnectionError("temporary"), response]
            payload = request_payload(default_config())

        self.assertEqual(payload, valid_payload())
        self.assertEqual(session.get.call_count, 2)

    def test_fetch_saves_payload(self):
        payload = valid_payload()
        with tempfile.TemporaryDirectory() as directory:
            config = replace(default_config(), output=Path(directory) / "weather.json")
            with patch("api_request.request_payload", return_value=payload):
                result = fetch_data(config)
            record = json.loads(config.output.read_text(encoding="utf-8"))
            self.assertEqual(result, payload)
            self.assertEqual(record["data"], payload)
            self.assertIn("fetched_at", record)


if __name__ == "__main__":
    unittest.main()
