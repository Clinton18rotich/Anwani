import unittest
from datetime import datetime, timezone

from scripts.place_repository_postgres import PostgresPlaceRepository


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.row = None
        self.rows = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        self.connection.statements.append((" ".join(query.split()), params))
        if "SELECT ap.destination_type" in query:
            self.row = self.connection.address_row
        elif "SELECT r.place_id" in query:
            self.row = self.connection.place_row
        elif "SELECT request_sha256, place_id" in query:
            self.row = self.connection.idempotency_row
        elif "SELECT name_value" in query:
            self.rows = self.connection.name_rows

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, fail_at=None, place_row=None, name_rows=None, address_row=None):
        self.fail_at = fail_at
        self.place_row = place_row
        self.address_row = address_row
        self.name_rows = name_rows or []
        self.idempotency_row = None
        self.statements = []
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.committed = exc_type is None
        self.rolled_back = exc_type is not None
        return False

    def cursor(self):
        return FakeCursor(self)


class ConnectionFactory:
    def __init__(self, connection):
        self.connection = connection

    def __call__(self):
        return self.connection


def sample_place():
    timestamp = datetime(2026, 12, 19, tzinfo=timezone.utc)
    return {
        "place_id": "ANW-0123456789ABCDEF0123456789ABCDEF",
        "created_by_principal_ref": "client:test",
        "version_record": {
            "place_class": "rural.homestead",
            "lifecycle_status": "candidate",
            "privacy_class": "private_residential",
            "verification_status": "UNASSESSED",
            "verification_scope": None,
            "valid_from": None,
            "valid_to": None,
            "sources": [],
            "recorded_at": timestamp.isoformat(),
            "recorded_by_principal_ref": "client:test",
        },
        "names": [{
            "value": "Sample homestead", "language": "en",
            "name_type": "local", "source_ref": None,
            "valid_from": None, "valid_to": None,
        }],
    }


class PostgresPlaceRepositoryTests(unittest.TestCase):
    def test_create_is_one_atomic_transaction_with_first_version_and_name(self):
        connection = FakeConnection()
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        repository.create_place(sample_place())
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        sql = [statement for statement, _ in connection.statements]
        self.assertIn("INSERT INTO kg_place.place_records (place_id, created_by_principal_ref, current_version) VALUES (%s, %s, 1)", sql)
        self.assertTrue(any("INSERT INTO kg_place.place_record_versions" in item for item in sql))
        self.assertTrue(any("INSERT INTO kg_place.place_names" in item for item in sql))
        self.assertTrue(any("INSERT INTO kg_place.place_events" in item for item in sql))

    def test_idempotent_create_inserts_identity_and_key_in_one_transaction(self):
        connection = FakeConnection()
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        place = sample_place()
        result = repository.create_place_idempotent(
            "chukua", "request-001", "a" * 64, place
        )
        self.assertEqual(result, place["place_id"])
        self.assertTrue(connection.committed)
        sql = [statement for statement, _ in connection.statements]
        self.assertTrue(any("pg_advisory_xact_lock" in item for item in sql))
        self.assertTrue(any("INSERT INTO kg_place.place_records" in item for item in sql))
        self.assertTrue(any("INSERT INTO kg_place.place_creation_idempotency" in item for item in sql))

    def test_idempotent_retry_returns_original_id_without_second_insert(self):
        connection = FakeConnection()
        connection.idempotency_row = (
            "a" * 64, "ANW-ORIGINAL000000000000000000000000"
        )
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        result = repository.create_place_idempotent(
            "chukua", "request-001", "a" * 64, sample_place()
        )
        self.assertEqual(result, "ANW-ORIGINAL000000000000000000000000")
        self.assertTrue(connection.committed)
        self.assertFalse(any(
            "INSERT INTO kg_place.place_records" in query
            for query, _ in connection.statements
        ))

    def test_idempotency_key_reuse_with_different_payload_is_rejected(self):
        connection = FakeConnection()
        connection.idempotency_row = (
            "a" * 64, "ANW-ORIGINAL000000000000000000000000"
        )
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        with self.assertRaisesRegex(Exception, "IDEMPOTENCY_KEY_REUSED"):
            repository.create_place_idempotent(
                "chukua", "request-001", "b" * 64, sample_place()
            )
        self.assertTrue(connection.rolled_back)
        self.assertFalse(any(
            "INSERT INTO kg_place.place_records" in query
            for query, _ in connection.statements
        ))

    def test_idempotency_digest_is_validated_before_database_access(self):
        connection = FakeConnection()
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        with self.assertRaises(ValueError):
            repository.create_place_idempotent(
                "chukua", "request-001", "not-a-digest", sample_place()
            )
        self.assertEqual(connection.statements, [])

    def test_read_uses_current_version_and_returns_names(self):
        connection = FakeConnection(
            place_row=(
                "ANW-0123456789ABCDEF0123456789ABCDEF", 1,
                "rural.homestead", "candidate", "private_residential",
                "UNASSESSED", None, None, None, "[]",
                datetime(2026, 12, 19, tzinfo=timezone.utc),
            ),
            name_rows=[("Sample homestead", "en", "local", None, None, None)],
        )
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        result = repository.get_place("ANW-0123456789ABCDEF0123456789ABCDEF")
        self.assertEqual(result["record_version"], 1)
        self.assertEqual(result["names"][0]["value"], "Sample homestead")
        self.assertTrue(any("r.current_version" in query for query, _ in connection.statements))

    def test_missing_place_returns_none(self):
        connection = FakeConnection(place_row=None)
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        self.assertIsNone(repository.get_place("ANW-0123456789ABCDEF0123456789ABCDEF"))

    def test_address_lookup_reads_only_requested_public_profile_version(self):
        connection = FakeConnection(address_row=(
            "farm_entrance", "provisional",
            {"source_record_refs": ["SRC-001"]},
            datetime(2026, 12, 19, tzinfo=timezone.utc),
            "USER_SUBMITTED", ["SRC-001"], "Public farm entrance",
        ))
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        result = repository.get_address_version(
            "ANW-0123456789ABCDEF0123456789ABCDEF", 4
        )
        self.assertEqual(result["destination_type"], "farm_entrance")
        self.assertEqual(result["resolution_status"], "provisional")
        self.assertEqual(result["description"], "Public farm entrance")
        self.assertEqual(result["provenance"]["source_record_refs"], ["SRC-001"])
        query, params = connection.statements[0]
        self.assertEqual(params, (4, "ANW-0123456789ABCDEF0123456789ABCDEF"))
        self.assertIn("ap.lifecycle_status = 'active'", query)
        self.assertIn("pv.privacy_class IN ('public_reference', 'public_listing')", query)
        self.assertNotIn("private_spatial_payloads", query)
        self.assertNotIn("geometry", query.lower())
        self.assertTrue(connection.committed)

    def test_address_lookup_rejects_invalid_identity_or_version_before_database_access(self):
        connection = FakeConnection()
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        with self.assertRaises(ValueError):
            repository.get_address_version("", 1)
        with self.assertRaises(ValueError):
            repository.get_address_version("ANW-VALID", 0)
        with self.assertRaises(ValueError):
            repository.get_address_version("ANW-VALID", True)
        self.assertEqual(connection.statements, [])

    def test_missing_address_profile_version_returns_none(self):
        connection = FakeConnection(address_row=None)
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        self.assertIsNone(repository.get_address_version("ANW-VALID", 2))

    def test_connection_context_rolls_back_when_insert_fails(self):
        class FailingCursor(FakeCursor):
            def execute(self, query, params=None):
                if "INSERT INTO kg_place.place_record_versions" in query:
                    raise RuntimeError("simulated constraint failure")
                super().execute(query, params)

        class FailingConnection(FakeConnection):
            def cursor(self):
                return FailingCursor(self)

        connection = FailingConnection()
        repository = PostgresPlaceRepository(ConnectionFactory(connection))
        with self.assertRaises(RuntimeError):
            repository.create_place(sample_place())
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)


if __name__ == "__main__":
    unittest.main()
