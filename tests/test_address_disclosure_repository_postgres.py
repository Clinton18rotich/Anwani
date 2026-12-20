import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from scripts.address_disclosure_repository_postgres import (
    DisclosureIdempotencyConflict,
    PostgresAddressDisclosureRepository,
)


class Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.row = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        compact = " ".join(query.split())
        self.connection.calls.append((compact, params))
        if "SELECT grant_id, request_sha256" in compact:
            self.row = self.connection.existing
        elif "SELECT g.grant_id" in compact:
            self.row = self.connection.grant_row

    def fetchone(self):
        return self.row


class Connection:
    def __init__(self, existing=None, grant_row=None):
        self.existing = existing
        self.grant_row = grant_row
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.committed = exc_type is None
        return False

    def cursor(self):
        return Cursor(self)


class Factory:
    def __init__(self, connection):
        self.connection = connection

    def __call__(self):
        return self.connection


def sample_grant():
    now = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    return {
        "grant_id": str(uuid4()), "address_id": "ANW-PLACE-001",
        "address_version": 3, "client_id": "chukua",
        "idempotency_key": "request-001", "request_sha256": "a" * 64,
        "shipment_reference": "CHU-SHIP-1", "participant_ref": "user:1",
        "participant_role": "recipient", "purpose": "parcel_delivery",
        "fields": ["precise_point"], "consent_evidence_ref": "consent:123",
        "granted_by_principal_ref": "user:1", "granted_at": now,
        "expires_at": now + timedelta(hours=2),
    }


class PostgresAddressDisclosureRepositoryTests(unittest.TestCase):
    def test_create_grant_is_idempotent_and_appends_issued_audit_event(self):
        connection = Connection()
        repository = PostgresAddressDisclosureRepository(Factory(connection))
        grant = sample_grant()
        result = repository.create_grant(grant)
        self.assertEqual(result, grant["grant_id"])
        sql = [query for query, _ in connection.calls]
        self.assertTrue(any("pg_advisory_xact_lock" in query for query in sql))
        self.assertTrue(any("INSERT INTO kg_place.address_disclosure_grants" in query for query in sql))
        self.assertTrue(any("'issued'" in query for query in sql))
        self.assertTrue(connection.committed)

    def test_same_idempotency_digest_returns_original_grant_without_insert(self):
        original = str(uuid4())
        connection = Connection(existing=(original, "a" * 64))
        repository = PostgresAddressDisclosureRepository(Factory(connection))
        grant = sample_grant()
        self.assertEqual(repository.create_grant(grant), original)
        self.assertFalse(any(
            "INSERT INTO kg_place.address_disclosure_grants" in query
            for query, _ in connection.calls
        ))

    def test_changed_request_digest_rejects_idempotency_reuse(self):
        connection = Connection(existing=(str(uuid4()), "b" * 64))
        repository = PostgresAddressDisclosureRepository(Factory(connection))
        with self.assertRaises(DisclosureIdempotencyConflict):
            repository.create_grant(sample_grant())

    def test_get_grant_returns_binding_and_revocation_state(self):
        grant_id = str(uuid4())
        connection = Connection(grant_row=(
            grant_id, "ANW-PLACE-001", 3, "chukua", "CHU-SHIP-1",
            "user:1", "recipient", "parcel_delivery", ["precise_point"],
            "user:1", datetime(2026, 12, 20, 12, tzinfo=timezone.utc),
            datetime(2026, 12, 20, 14, tzinfo=timezone.utc), True,
        ))
        result = PostgresAddressDisclosureRepository(Factory(connection)).get_grant(grant_id)
        self.assertEqual(result["address_id"], "ANW-PLACE-001")
        self.assertEqual(result["fields"], ["precise_point"])
        self.assertTrue(result["revoked_at"])

    def test_invalid_grant_id_never_queries_database(self):
        connection = Connection()
        self.assertIsNone(PostgresAddressDisclosureRepository(Factory(connection)).get_grant("not-a-uuid"))
        self.assertEqual(connection.calls, [])


if __name__ == "__main__":
    unittest.main()
