import unittest
from datetime import date, datetime, timezone

from scripts.place_history_service import PlaceHistoryService
from scripts.place_registry import PlaceRegistryError, Principal


class FakeHistoryRepository:
    def __init__(self):
        self.record = {
            "place_id": "ANW-0123456789ABCDEF0123456789ABCDEF",
            "privacy_class": "public_reference",
            "record_version": 2,
        }
        self.results = [dict(self.record)]
        self.calls = []

    def get_as_of(self, place_id, as_of_date, known_as_of=None):
        self.calls.append(("get", place_id, as_of_date, known_as_of))
        return self.record

    def timeline(self, place_id):
        self.calls.append(("timeline", place_id))
        return [{"event_type": "attributes_revised"}]

    def search_name(self, name, as_of_date, known_as_of=None, limit=20):
        self.calls.append(("search", name, as_of_date, known_as_of, limit))
        return self.results


class PlaceHistoryServiceTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeHistoryRepository()
        self.service = PlaceHistoryService(self.repo)
        self.when = date(2020, 1, 1)

    def test_historical_lookup_requires_scope(self):
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.get_as_of(Principal("client:a", frozenset()), self.repo.record["place_id"], self.when)
        self.assertEqual(error.exception.code, "PERMISSION_DENIED")

    def test_private_place_is_not_returned_without_private_scope(self):
        self.repo.record["privacy_class"] = "private_residential"
        principal = Principal("client:a", frozenset({"places:history:read"}))
        with self.assertRaises(PlaceRegistryError) as error:
            self.service.get_as_of(principal, self.repo.record["place_id"], self.when)
        self.assertEqual(error.exception.code, "PRIVATE_PLACE_ACCESS_DENIED")

    def test_private_name_search_candidates_are_filtered(self):
        self.repo.results = [
            {"place_id": "ANW-PUBLIC12345678", "privacy_class": "public_reference"},
            {"place_id": "ANW-PRIVATE12345678", "privacy_class": "private_residential"},
        ]
        principal = Principal("client:a", frozenset({"places:search"}))
        result = self.service.search_name(principal, "Waigeri", self.when)
        self.assertEqual(len(result["matches"]), 1)
        self.assertFalse(result["ambiguous"])

    def test_search_reports_ambiguity_without_merging(self):
        self.repo.results = [
            {"place_id": "ANW-ONE12345678", "privacy_class": "public_reference"},
            {"place_id": "ANW-TWO12345678", "privacy_class": "public_reference"},
        ]
        principal = Principal("client:a", frozenset({"places:search"}))
        result = self.service.search_name(principal, "Waigeri", self.when)
        self.assertTrue(result["ambiguous"])
        self.assertEqual(len(result["matches"]), 2)

    def test_timeline_requires_history_scope(self):
        principal = Principal("client:a", frozenset({"places:history:read"}))
        self.assertEqual(self.service.timeline(principal, self.repo.record["place_id"])[0]["event_type"],
                         "attributes_revised")

    def test_date_validation(self):
        principal = Principal("client:a", frozenset({"places:history:read"}))
        with self.assertRaises(PlaceRegistryError):
            self.service.get_as_of(principal, self.repo.record["place_id"], "2020-01-01")


if __name__ == "__main__":
    unittest.main()
