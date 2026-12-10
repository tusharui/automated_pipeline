import unittest
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
from dotenv import load_dotenv

from ingest import connection_params, insert_record


class IngestIntegrationTests(unittest.TestCase):
    def test_duplicate_payload_inserts_one_row(self):
        load_dotenv()
        try:
            connection = psycopg2.connect(**connection_params())
        except psycopg2.OperationalError as exc:
            self.skipTest(f"postgres unavailable: {exc}")

        payload = {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "integration-test",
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
        try:
            first = insert_record(payload, connection)
            second = insert_record(payload, connection)
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT count(*) FROM weather_readings "
                    "WHERE source = %s AND fetched_at = %s",
                    (payload["source"], payload["fetched_at"]),
                )
                count = cursor.fetchone()[0]
        finally:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM weather_readings WHERE source = %s AND fetched_at = %s",
                    (payload["source"], payload["fetched_at"]),
                )
            connection.commit()
            connection.close()

        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
