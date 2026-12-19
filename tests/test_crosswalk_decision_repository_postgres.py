import unittest
from scripts.crosswalk_decision_repository_postgres import PostgresCrosswalkDecisionRepository


class Cursor:
    def __init__(self, conn): self.conn, self.rows = conn, []
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def execute(self, query, params=None): self.conn.calls.append((" ".join(query.split()), params))
    def fetchall(self): return self.rows


class Connection:
    def __init__(self): self.calls=[]; self.committed=False; self.rolled_back=False
    def __enter__(self): return self
    def __exit__(self, typ, *args):
        self.committed = typ is None
        self.rolled_back = typ is not None
        return False
    def cursor(self): return Cursor(self)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.connection = Connection()
        self.repository = PostgresCrosswalkDecisionRepository(lambda: self.connection)
        self.event = {
            "decision_id":"DEC-1", "relationship_id":"REL-1",
            "from_source_ref":"SRC-003", "from_record_ref":"VILL-1",
            "to_source_ref":"SRC-004", "to_record_ref":"WARD-1",
            "relationship_type":"part_of", "decision":"corroborate",
            "resulting_status":"corroborated", "reviewer_ref":"private-ref",
            "reviewer_role":"senior_geography_reviewer",
            "reason":"The source documents support this relationship.",
            "evidence_refs":[{"source_ref":"SRC-003","source_record_ref":"NOTICE-1","evidence_location":"page 14"}],
            "valid_from":"2020-01-01", "valid_to":None,
            "recorded_at":"2026-12-19T08:00:00Z",
        }

    def test_append_uses_parameterised_insert_and_jsonb(self):
        self.repository.append_decision(self.event)
        query, params = self.connection.calls[0]
        self.assertIn("INSERT INTO kg_place.crosswalk_decision_events", query)
        self.assertIn("%s::jsonb", query)
        self.assertEqual(params[0], "DEC-1")
        self.assertIn('"source_ref": "SRC-003"', params[12])
        self.assertTrue(self.connection.committed)

    def test_append_failure_rolls_back(self):
        class BadCursor(Cursor):
            def execute(self, query, params=None): raise RuntimeError("db failure")
        class BadConnection(Connection):
            def cursor(self): return BadCursor(self)
        connection = BadConnection()
        repository = PostgresCrosswalkDecisionRepository(lambda: connection)
        with self.assertRaises(RuntimeError): repository.append_decision(self.event)
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)

    def test_history_limit_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 500"):
            self.repository.list_decisions("REL-1", 501)

    def test_history_query_is_parameterised_and_ordered(self):
        self.repository.list_decisions("REL-1", 20)
        query, params = self.connection.calls[0]
        self.assertIn("ORDER BY recorded_at, decision_id", query)
        self.assertEqual(params, ("REL-1", 20))


if __name__ == "__main__": unittest.main()
