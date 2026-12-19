import unittest
from pathlib import Path

from scripts.historical_event_repository_postgres import PostgresHistoricalEventRepository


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


class HistoricalEventRepositoryTests(unittest.TestCase):
    def test_append_is_parameterised_and_preserves_event_evidence(self):
        connection = Connection()
        repository = PostgresHistoricalEventRepository(lambda: connection)
        event = {
            "event_id": "AHE-TEST000001",
            "event_type": "split",
            "subject_place_ids": ["ANW-PLACE000001"],
            "successor_place_ids": ["ANW-PLACE000002", "ANW-PLACE000003"],
            "valid_from": "2020-01-01",
            "valid_to": None,
            "recorded_at": "2026-12-19T10:00:00+00:00",
            "status": "candidate",
            "evidence_refs": ["SRC-045"],
            "relationship_note": "Source-backed candidate split pending review.",
        }
        repository.append_event(event)
        self.assertIn("INSERT INTO kg_place.historical_place_events", connection.query)
        self.assertIn("%s::jsonb", connection.query)
        self.assertEqual(connection.params[0], event["event_id"])
        self.assertEqual(connection.params[8], '["SRC-045"]')

    def test_connection_factory_must_be_callable(self):
        with self.assertRaises(TypeError):
            PostgresHistoricalEventRepository(None)


class HistoricalEventMigrationContractTests(unittest.TestCase):
    def test_draft_migration_has_append_only_event_table_and_reference_checks(self):
        path = Path(__file__).resolve().parents[1] / "db/migrations/003_place_identity_registry.sql"
        sql = path.read_text(encoding="utf-8")
        self.assertIn("This file is a DRAFT", sql)
        self.assertIn("CREATE TABLE kg_place.historical_place_events", sql)
        self.assertIn("chk_historical_event_cardinality", sql)
        self.assertIn("validate_historical_place_event_references", sql)
        self.assertIn("trg_historical_place_events_no_update_delete", sql)
        self.assertIn("trg_historical_place_events_no_truncate", sql)


if __name__ == "__main__":
    unittest.main()
