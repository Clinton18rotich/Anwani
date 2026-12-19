import unittest
from datetime import date, datetime, timezone

from scripts.historical_relationship_repository_postgres import HistoricalEventQueryRepository


class Cursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.connection.query = " ".join(query.split())
        self.connection.params = params

    def fetchall(self):
        return [(
            "AHE-TEST000001", "split", ["ANW-PLACE000001"],
            ["ANW-PLACE000002", "ANW-PLACE000003"], date(2020, 1, 1), None,
            datetime(2026, 12, 1, tzinfo=timezone.utc), "authoritatively_confirmed",
            ["SRC-045"], "Officially reviewed split.", "competent authority",
            datetime(2026, 12, 2, tzinfo=timezone.utc)
        )]


class Connection:
    def __init__(self):
        self.query = None
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return Cursor(self)


class HistoricalRelationshipRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.connection = Connection()
        self.repository = HistoricalEventQueryRepository(lambda: self.connection)

    def test_query_filters_by_place_and_time(self):
        result = self.repository.events_for_place(
            "ANW-PLACE000001", date(2020, 1, 1),
            datetime(2026, 12, 3, tzinfo=timezone.utc), False, 10
        )
        self.assertEqual(result[0]["event_type"], "split")
        self.assertIn("subject_place_ids @>", self.connection.query)
        self.assertIn("recorded_at <= %s", self.connection.query)
        self.assertEqual(self.connection.params[8], ["authoritatively_confirmed"])

    def test_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            self.repository.events_for_place("ANW-PLACE000001", limit=501)


if __name__ == "__main__":
    unittest.main()
