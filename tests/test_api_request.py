import json
import logging
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from api_request import default_config, fetch_data


class ApiRequestTests(unittest.TestCase):
    def test_fetch_saves_payload(self):
        payload = {
            "current": {
                "temperature_2m": 3.0,
                "relative_humidity_2m": 73,
                "wind_speed_10m": 5.4,
            }
        }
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
