import logging
import unittest
from unittest.mock import MagicMock

from ingest import insert_record


class IngestTests(unittest.TestCase):
    def test_insert_record_returns_new_row_id(self):
        payload = {
            "fetched_at": "2026-12-10T07:38:28+00:00",
            "source": "https://api.open-meteo.com/v1/forecast",
            "data": {
                "latitude": 40.71,
                "longitude": -74.0,
                "timezone": "America/New_York",
                "current": {
                    "temperature_2m": 3.0,
                    "relative_humidity_2m": 73,
                    "wind_speed_10m": 5.4,
                },
            },
        }
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (7,)

        result = insert_record(payload, connection)

        self.assertEqual(result, 7)
        cursor.execute.assert_called_once()
        connection.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()
