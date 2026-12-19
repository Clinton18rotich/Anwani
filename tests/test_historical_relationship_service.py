import unittest
from datetime import date, datetime, timezone

from scripts.historical_relationship_service import HistoricalRelationshipService
from scripts.place_registry import PlaceRegistryError, Principal


PID = "ANW-PLACE000001"


class FakeRepository:
    def __init__(self):
        self.calls = []
        self.events = [
            {"event_id": "AHE-TEST000001", "event_type": "split",
             "subject_place_ids": [PID],
             "successor_place_ids": ["ANW-PLACE000002", "ANW-PLACE000003"],
             "valid_from": "2020-01-01", "valid_to": None,
             "recorded_at": "2026-12-01T00:00:00+00:00",
             "status": "authoritatively_confirmed", "evidence_refs": ["SRC-045"],
             "relationship_note": "Officially reviewed historical split.",
             "review_role": "competent authority", "reviewed_at": "2026-12-02T00:00:00+00:00"}
        ]

    def events_for_place(self, *args):
        self.calls.append(args)
        return self.events


class HistoricalRelationshipServiceTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeRepository()
        self.service = HistoricalRelationshipService(self.repo)
        self.principal = Principal("client:history", frozenset({"places:history:read"}))

    def test_split_returns_successors_without_redirecting(self):
        result = self.service.history_for_place(self.principal, PID)
        event = result["events"][0]
        self.assertEqual(event["direction_from_requested_place"], "predecessor")
        self.assertEqual(event["related_place_ids"],
                         ["ANW-PLACE000002", "ANW-PLACE000003"])
        self.assertFalse(result["destination_redirected"])

    def test_lookup_requires_history_scope(self):
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.history_for_place(Principal("client:no", frozenset()), PID)
        self.assertEqual(error.exception.code, "PERMISSION_DENIED")

    def test_invalid_place_id_rejected(self):
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.history_for_place(self.principal, "Waigeri")
        self.assertEqual(error.exception.code, "INVALID_PLACE_ID")

    def test_time_filters_are_forwarded(self):
        when = date(2020, 1, 1)
        known = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.service.history_for_place(self.principal, PID, when, known, False, 25)
        self.assertEqual(self.repo.calls[0], (PID, when, known, False, 25))

    def test_same_identity_rename_is_not_a_successor_redirect(self):
        self.repo.events = [{
            "event_id": "AHE-TEST000002", "event_type": "renamed",
            "subject_place_ids": [PID], "successor_place_ids": [PID],
            "valid_from": "2020-01-01", "valid_to": None,
            "recorded_at": "2026-12-01T00:00:00+00:00", "status": "candidate",
            "evidence_refs": ["SRC-045"], "relationship_note": "Candidate historical rename.",
            "review_role": None, "reviewed_at": None
        }]
        result = self.service.history_for_place(self.principal, PID)
        self.assertEqual(result["events"][0]["direction_from_requested_place"], "same_identity")
        self.assertEqual(result["events"][0]["related_place_ids"], [])
        self.assertFalse(result["destination_redirected"])


if __name__ == "__main__":
    unittest.main()
