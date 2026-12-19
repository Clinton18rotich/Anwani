import unittest
from datetime import date, datetime, timezone

from scripts.place_history_postgres import PlaceHistoryRepository


class Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        self.connection.queries.append((" ".join(query.split()), params))
        if "FROM kg_place.place_record_versions" in query:
            self.rows = [(
                "ANW-0123456789ABCDEF0123456789ABCDEF", 2, "rural.homestead",
                "active", "public_reference", "COMMUNITY_CORROBORATED", None,
                date(2020, 1, 1), None, [], datetime(2026, 12, 1, tzinfo=timezone.utc)
            )]
        elif "FROM kg_place.place_names" in query and "JOIN kg_place.place_record_versions" not in query:
            self.rows = [("Waigeri", "sw", "local", "SRC-1", date(2020, 1, 1), None,
                          datetime(2026, 12, 1, tzinfo=timezone.utc))]
        elif "FROM kg_place.place_relationships" in query:
            self.rows = [("located_within", "ANW-OTHER12345678", "candidate",
                          date(2020, 1, 1), None, [], datetime(2026, 12, 1, tzinfo=timezone.utc))]
        elif "FROM kg_place.place_events" in query:
            self.rows = [(1, 2, "attributes_revised", "client:test", "reviewed",
                          {"status": "active"}, datetime(2026, 12, 1, tzinfo=timezone.utc))]
        elif "FROM kg_place.place_names n" in query:
            self.rows = [("ANW-0123456789ABCDEF0123456789ABCDEF", 2, "Waigeri",
                          "sw", "local", "SRC-1", date(2020, 1, 1), None,
                          datetime(2026, 12, 1, tzinfo=timezone.utc), "rural.homestead",
                          "active", "public_reference", "COMMUNITY_CORROBORATED")]

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class Connection:
    def __init__(self):
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return Cursor(self)


class HistoryRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.connection = Connection()
        self.repository = PlaceHistoryRepository(lambda: self.connection)

    def test_get_as_of_returns_version_names_and_relationships(self):
        result = self.repository.get_as_of(
            "ANW-0123456789ABCDEF0123456789ABCDEF", date(2022, 1, 1)
        )
        self.assertEqual(result["record_version"], 2)
        self.assertEqual(result["names"][0]["value"], "Waigeri")
        self.assertEqual(result["relationships"][0]["status"], "candidate")
        self.assertTrue(any("valid_from <= %s" in query for query, _ in self.connection.queries))

    def test_known_as_of_is_applied_to_recorded_time(self):
        known = datetime(2026, 12, 2, tzinfo=timezone.utc)
        self.repository.get_as_of("ANW-0123456789ABCDEF0123456789ABCDEF", date(2022, 1, 1), known)
        params = self.connection.queries[0][1]
        self.assertEqual(params[1], known)
        self.assertEqual(params[2], known)

    def test_timeline_returns_audit_events(self):
        events = self.repository.timeline("ANW-0123456789ABCDEF0123456789ABCDEF")
        self.assertEqual(events[0]["event_type"], "attributes_revised")
        self.assertEqual(events[0]["metadata"]["status"], "active")

    def test_name_search_returns_ambiguous_candidates_without_merging(self):
        results = self.repository.search_name("Waigeri", date(2022, 1, 1))
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["place_id"], "ANW-0123456789ABCDEF0123456789ABCDEF")
        self.assertIn("LIMIT %s", self.connection.queries[-1][0])

    def test_search_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            self.repository.search_name("Waigeri", date(2022, 1, 1), limit=1000)


if __name__ == "__main__":
    unittest.main()
