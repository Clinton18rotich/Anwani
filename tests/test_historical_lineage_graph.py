import unittest
from scripts.historical_relationship_service import HistoricalRelationshipService
from scripts.place_registry import Principal

A = "ANW-PLACE000001"
B = "ANW-PLACE000002"
C = "ANW-PLACE000003"


def event(event_id, subjects, successors, event_type="split"):
    return {
        "event_id": event_id, "event_type": event_type,
        "subject_place_ids": subjects, "successor_place_ids": successors,
        "valid_from": "2000-01-01", "valid_to": None,
        "recorded_at": "2026-12-01T00:00:00+00:00",
        "status": "authoritatively_confirmed", "evidence_refs": ["SRC-045"],
        "relationship_note": "Reviewed administrative history evidence.",
    }


class FakeRepository:
    def __init__(self, events):
        self.events = events

    def events_for_place(self, place_id, *args):
        return [item for item in self.events
                if place_id in item["subject_place_ids"] + item["successor_place_ids"]]


class HistoricalLineageGraphTests(unittest.TestCase):
    def setUp(self):
        self.principal = Principal("client:lineage", frozenset({"places:history:read"}))

    def test_split_branch_is_preserved(self):
        repository = FakeRepository([event("AHE-TEST000001", [A], [B, C])])
        result = HistoricalRelationshipService(repository).lineage_graph(self.principal, A)
        self.assertEqual({item["place_id"] for item in result["nodes"]}, {A, B, C})
        self.assertEqual(result["branch_points"][0]["successors"], [B, C])
        self.assertFalse(result["destination_redirected"])
        self.assertFalse(result["automatic_successor_selection"])
        self.assertFalse(result["cycle_detected"])

    def test_multigeneration_lineage_is_traversed(self):
        repository = FakeRepository([
            event("AHE-TEST000002", [A], [B], "transferred"),
            event("AHE-TEST000003", [B], [C], "transferred"),
        ])
        result = HistoricalRelationshipService(repository).lineage_graph(self.principal, A)
        self.assertEqual({item["place_id"] for item in result["nodes"]}, {A, B, C})
        self.assertEqual(len(result["events"]), 2)

    def test_cycle_is_reported_not_resolved(self):
        repository = FakeRepository([
            event("AHE-TEST000004", [A], [B], "transferred"),
            event("AHE-TEST000005", [B], [A], "transferred"),
        ])
        result = HistoricalRelationshipService(repository).lineage_graph(self.principal, A)
        self.assertTrue(result["cycle_detected"])
        self.assertFalse(result["destination_redirected"])

    def test_graph_limits_are_enforced(self):
        service = HistoricalRelationshipService(FakeRepository([
            event("AHE-TEST000006", [A], [B, C])
        ]))
        with self.assertRaises(Exception):
            service.lineage_graph(self.principal, A, max_nodes=0)
        result = service.lineage_graph(self.principal, A, max_nodes=2)
        self.assertTrue(result["truncated"])
        self.assertLessEqual(len(result["nodes"]), 2)

    def test_graph_requires_scope(self):
        service = HistoricalRelationshipService(FakeRepository([]))
        with self.assertRaises(Exception):
            service.lineage_graph(Principal("client:none", frozenset()), A)


if __name__ == "__main__":
    unittest.main()
