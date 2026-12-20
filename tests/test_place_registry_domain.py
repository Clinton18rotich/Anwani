import unittest
from datetime import datetime, timezone

from scripts.place_registry import (
    PlaceRegistry, PlaceRegistryError, Principal, validate_place_candidate,
)


class MemoryRepository:
    def __init__(self):
        self.records = {}

    def create_place(self, place):
        if place["place_id"] in self.records:
            raise RuntimeError("duplicate")
        self.records[place["place_id"]] = place

    def get_place(self, place_id):
        record = self.records.get(place_id)
        if record is None:
            return None
        version = record["version_record"]
        return {
            "place_id": place_id,
            "record_version": version["version"],
            "place_class": version["place_class"],
            "lifecycle_status": version["lifecycle_status"],
            "privacy_class": version["privacy_class"],
            "verification_status": version["verification_status"],
            "verification_scope": version.get("verification_scope"),
            "sources": version.get("sources", []),
            "valid_from": version.get("valid_from"),
            "valid_to": version.get("valid_to"),
            "names": record["names"],
        }

    def append_place_version(self, place_id, version):
        record = self.records[place_id]
        if record["version_record"]["version"] != version["expected_version"]:
            raise RuntimeError("version conflict")
        record["version_record"] = {"version": version["expected_version"] + 1, **version}
        record["names"] = list(record["names"])

    def append_name(self, place_id, version, name):
        record = self.records[place_id]
        if record["version_record"]["version"] != version:
            raise RuntimeError("version conflict")
        record["names"].append(name)

    def append_relationship(self, place_id, version, relationship):
        record = self.records[place_id]
        if record["version_record"]["version"] != version:
            raise RuntimeError("version conflict")
        record.setdefault("relationships", []).append(relationship)


def candidate(**overrides):
    value = {
        "place_class": "rural.homestead",
        "names": [{
            "value": "Waigeri",
            "language": "en",
            "name_type": "local",
            "valid_from": "2020-01-01",
        }],
        "privacy_class": "private_residential",
    }
    value.update(overrides)
    return value


class IdempotentMemoryRepository(MemoryRepository):
    def __init__(self):
        super().__init__()
        self.keys = {}

    def create_place_idempotent(self, client_id, idempotency_key, request_sha256, place):
        key = (client_id, idempotency_key)
        previous = self.keys.get(key)
        if previous:
            if previous[0] != request_sha256:
                raise RuntimeError("IDEMPOTENCY_KEY_REUSED")
            return previous[1]
        self.create_place(place)
        self.keys[key] = (request_sha256, place["place_id"])
        return place["place_id"]


class PlaceRegistryDomainTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepository()
        self.service = PlaceRegistry(
            self.repo,
            clock=lambda: datetime(2026, 12, 19, tzinfo=timezone.utc),
        )
        self.writer = Principal("client:test", frozenset({"places:create", "places:read"}))


    def test_idempotent_create_returns_same_permanent_id_on_replay(self):
        repository = IdempotentMemoryRepository()
        service = PlaceRegistry(repository, clock=lambda: datetime(2026, 12, 19, tzinfo=timezone.utc))
        first = service.create_candidate_idempotent(self.writer, candidate(), "create-001")
        replay = service.create_candidate_idempotent(self.writer, candidate(), "create-001")
        self.assertEqual(first["place_id"], replay["place_id"])
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(len(repository.records), 1)

    def test_idempotency_key_cannot_be_reused_for_different_place_payload(self):
        repository = IdempotentMemoryRepository()
        service = PlaceRegistry(repository, clock=lambda: datetime(2026, 12, 19, tzinfo=timezone.utc))
        service.create_candidate_idempotent(self.writer, candidate(), "create-002")
        with self.assertRaises(PlaceRegistryError) as error:
            service.create_candidate_idempotent(self.writer, candidate(place_class="rural.market"), "create-002")
        self.assertEqual(error.exception.code, "IDEMPOTENCY_CONFLICT")

    def test_idempotent_create_requires_durable_repository_support(self):
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.create_candidate_idempotent(self.writer, candidate(), "create-003")
        self.assertEqual(error.exception.code, "IDEMPOTENCY_UNAVAILABLE")

    def test_create_candidate_issues_opaque_id_and_starts_unverified(self):
        result = self.service.create_candidate(self.writer, candidate())
        self.assertRegex(result["place_id"], r"^ANW-[A-F0-9]{32}$")
        self.assertEqual(result["record_version"], 1)
        self.assertEqual(result["verification_status"], "UNASSESSED")
        self.assertEqual(result["lifecycle_status"], "candidate")

    def test_create_requires_scope(self):
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.create_candidate(Principal("client:no", frozenset()), candidate())
        self.assertEqual(error.exception.code, "PERMISSION_DENIED")

    def test_geography_places_read_scope_can_read_public_canonical_place(self):
        result = self.service.create_candidate(
            self.writer, candidate(privacy_class="public_reference")
        )
        principal = Principal("client:geography-reader", frozenset({"geography:places:read"}))
        self.assertEqual(
            self.service.get_place(principal, result["place_id"])["place_id"],
            result["place_id"],
        )

    def test_private_place_read_requires_separate_scope(self):
        result = self.service.create_candidate(self.writer, candidate())
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.get_place(self.writer, result["place_id"])
        self.assertEqual(error.exception.code, "PRIVATE_PLACE_ACCESS_DENIED")

    def test_private_place_can_be_read_with_explicit_scope(self):
        result = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:authorised", frozenset({"places:read", "places:private:read"}))
        self.assertEqual(self.service.get_place(principal, result["place_id"])["place_id"], result["place_id"])

    def test_invalid_place_class_rejected(self):
        with self.assertRaises(PlaceRegistryError) as error:
            validate_place_candidate(candidate(place_class="Rural Homestead"))
        self.assertEqual(error.exception.code, "INVALID_PLACE_CLASS")

    def test_missing_name_rejected(self):
        with self.assertRaises(PlaceRegistryError) as error:
            validate_place_candidate(candidate(names=[]))
        self.assertEqual(error.exception.code, "PLACE_NAME_REQUIRED")

    def test_invalid_name_language_rejected(self):
        bad = candidate(names=[{"value":"x","language":"EN_us","name_type":"local","valid_from":"2020-01-01"}])
        with self.assertRaises(PlaceRegistryError) as error:
            validate_place_candidate(bad)
        self.assertEqual(error.exception.code, "INVALID_NAME_LANGUAGE")

    def test_validity_interval_rejected_when_reversed(self):
        with self.assertRaises(PlaceRegistryError) as error:
            validate_place_candidate(candidate(valid_from="2025-01-01", valid_to="2024-01-01"))
        self.assertEqual(error.exception.code, "INVALID_VALIDITY_INTERVAL")

    def test_authority_confirmation_requires_source_evidence(self):
        with self.assertRaises(PlaceRegistryError) as error:
            validate_place_candidate(candidate(verification_status="AUTHORITY_CONFIRMED"))
        self.assertEqual(error.exception.code, "VERIFICATION_EVIDENCE_REQUIRED")


    def test_revision_creates_next_version(self):
        created = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:editor", frozenset({"places:update"}))
        revised = self.service.revise_place(principal, created["place_id"], 1, {"privacy_class": "public_reference"})
        self.assertEqual(revised["record_version"], 2)
        self.assertEqual(revised["privacy_class"], "public_reference")

    def test_revision_requires_expected_current_version(self):
        created = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:editor", frozenset({"places:update"}))
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.revise_place(principal, created["place_id"], 2, {"privacy_class": "public_reference"})
        self.assertEqual(error.exception.code, "PLACE_VERSION_CONFLICT")

    def test_revision_requires_update_scope(self):
        created = self.service.create_candidate(self.writer, candidate())
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.revise_place(self.writer, created["place_id"], 1, {"privacy_class": "public_reference"})
        self.assertEqual(error.exception.code, "PERMISSION_DENIED")

    def test_add_name_requires_separate_scope_and_preserves_version(self):
        created = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:names", frozenset({"places:names:create"}))
        result = self.service.add_name(principal, created["place_id"], 1, {
            "value": "Local alternative", "language": "sw", "name_type": "alias"
        })
        self.assertTrue(result["name_added"])
        self.assertEqual(self.repo.get_place(created["place_id"])["names"][-1]["value"], "Local alternative")

    def test_relationship_is_candidate_by_default(self):
        created = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:relations", frozenset({"places:relationships:create"}))
        target = "ANW-0123456789ABCDEF0123456789ABCDEF"
        result = self.service.add_relationship(principal, created["place_id"], 1, {
            "target_place_id": target, "relationship_type": "located_within"
        })
        self.assertEqual(result["relationship_status"], "candidate")

    def test_self_relationship_rejected(self):
        created = self.service.create_candidate(self.writer, candidate())
        principal = Principal("client:relations", frozenset({"places:relationships:create"}))
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.add_relationship(principal, created["place_id"], 1, {
                "target_place_id": created["place_id"], "relationship_type": "part_of"
            })
        self.assertEqual(error.exception.code, "INVALID_RELATIONSHIP_TARGET")

    def test_candidate_source_refs_are_deduplicated(self):
        value = validate_place_candidate(candidate(sources=["SRC-001", "SRC-001"]))
        self.assertEqual(value["sources"], ["SRC-001"])


if __name__ == "__main__":
    unittest.main()
