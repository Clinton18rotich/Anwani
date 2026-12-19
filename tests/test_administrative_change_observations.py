import unittest

from scripts.validate_administrative_change_observations import (
    AdministrativeChangeObservationError,
    validate,
)


SOURCE = {"sources": [{"source_id": "SRC-001"}]}
BASE = {
    "observation_id": "ACO-2026-00000001",
    "source_ref": "SRC-001",
    "event_type": "renamed",
    "status": "transcribed_candidate",
    "subject_source_record_refs": ["REGISTER-ROW-12"],
    "related_source_record_refs": [],
    "effective_from": "2020-01-01",
    "effective_to": None,
    "recorded_at": "2026-12-19T10:00:00Z",
    "evidence_location": "Gazette notice 12/2020, page 4",
    "observation_note": "The source appears to record an administrative name change.",
    "anwani_place_ids": [],
}


def document(item=None):
    return {
        "policy": {
            "observations_loaded": 1,
            "permanent_anwani_ids_assigned": 0,
            "no_name_only_identity_matching": True,
            "source_record_references_required": True,
            "legal_effect_not_inferred": True,
            "identity_events_require_separate_review": True,
        },
        "observations": [dict(BASE if item is None else item)],
    }


class AdministrativeChangeObservationTests(unittest.TestCase):
    def test_valid_source_observation(self):
        self.assertEqual(validate(document(), SOURCE)["observations"], 1)

    def test_unknown_source_rejected(self):
        item = dict(BASE, source_ref="SRC-999")
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_split_requires_two_related_source_records(self):
        item = dict(BASE, event_type="split")
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_merge_requires_two_subject_records(self):
        item = dict(BASE, event_type="merged")
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_naive_timestamp_rejected(self):
        item = dict(BASE, recorded_at="2026-12-19T10:00:00")
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_invalid_effective_interval_rejected(self):
        item = dict(BASE, effective_from="2021-01-01", effective_to="2020-01-01")
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_permanent_identity_assignment_rejected(self):
        item = dict(BASE, anwani_place_ids=["ANW-12345678"])
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(document(item), SOURCE)

    def test_duplicate_observation_id_rejected(self):
        doc = document()
        doc["observations"].append(dict(BASE))
        doc["policy"]["observations_loaded"] = 2
        with self.assertRaises(AdministrativeChangeObservationError):
            validate(doc, SOURCE)


if __name__ == "__main__":
    unittest.main()
