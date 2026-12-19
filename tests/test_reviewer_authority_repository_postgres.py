import unittest
from scripts.reviewer_authority_repository_postgres import PostgresReviewerAuthorityRepository


class Cursor:
    def __init__(self, conn): self.conn = conn
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def execute(self, query, params=None): self.conn.calls.append((" ".join(query.split()), params))
    def fetchall(self): return []


class Connection:
    def __init__(self): self.calls=[]; self.committed=False; self.rolled_back=False
    def __enter__(self): return self
    def __exit__(self, typ, *args):
        self.committed = typ is None
        self.rolled_back = typ is not None
        return False
    def cursor(self): return Cursor(self)


class ReviewerAuthorityRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.connection = Connection()
        self.repo = PostgresReviewerAuthorityRepository(lambda: self.connection)

    def test_grant_is_parameterised_and_sources_are_json(self):
        self.repo.append_grant({"event_id":"G1","principal_ref":"P1",
            "role":"geography_reviewer","issuer_ref":"I1",
            "grant_basis":"Reviewer completed onboarding.",
            "source_refs":["SRC-003"],"valid_from":"2026-01-01",
            "valid_to":None,"recorded_at":"2026-12-19T08:00:00Z"})
        query, params = self.connection.calls[0]
        self.assertIn("INSERT INTO kg_place.reviewer_authority_events", query)
        self.assertIn("%s::jsonb", query)
        self.assertEqual(params[5], '["SRC-003"]')
        self.assertTrue(self.connection.committed)

    def test_revocation_is_append_only_event(self):
        self.repo.append_revocation({"event_id":"R1","principal_ref":"P1",
            "grant_event_id":"G1","revoked_by":"ADMIN-1",
            "reason":"Appointment has ended.","recorded_at":"2026-12-19T09:00:00Z"})
        query, params = self.connection.calls[0]
        self.assertIn("'revoke'", query)
        self.assertEqual(params[2], "G1")

    def test_history_limit_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 500"):
            self.repo.list_events("P1", 0)

    def test_history_is_ordered_and_parameterised(self):
        self.repo.list_events("P1", 20)
        query, params = self.connection.calls[0]
        self.assertIn("ORDER BY recorded_at, event_id", query)
        self.assertEqual(params, ("P1", 20))


if __name__ == "__main__": unittest.main()
