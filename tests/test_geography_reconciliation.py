import unittest
from scripts.geography_reconciliation import ReconciliationError, generate_candidates, normalise_discovery_name

def record(source, ref, name, classification="national_admin_village", namespace="national_government_register", parents=None):
    return {"source_ref": source, "source_record_ref": ref, "source_name": name,
            "record_classification": classification, "source_namespace": namespace,
            "source_parent_refs": parents or []}

class GeographyReconciliationTests(unittest.TestCase):
    def test_normalisation_is_search_only(self):
        self.assertEqual(normalise_discovery_name("  KOINON—VILLAGE "), "koinon village")
    def test_exact_name_same_class_is_review_only(self):
        rows = [record("SRC-003", "A-1", "Koinon", parents=["LOC-1"]),
                record("SRC-020", "B-9", "KOINON", namespace="county_government_register", parents=["LOC-1"])]
        result = generate_candidates(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["discovery_strength"], "strong_review_candidate")
        self.assertEqual(result[0]["decision"], "human_review_required")
        self.assertFalse(result[0]["relationship_asserted"])
        self.assertFalse(result[0]["permanent_anwani_id_assigned"])
    def test_different_classification_is_name_collision(self):
        rows = [record("SRC-003", "A-1", "Kapletundo"),
                record("SRC-002", "B-9", "Kapletundo", "electoral_ward", "electoral_register")]
        self.assertEqual(generate_candidates(rows)[0]["discovery_strength"], "cross_classification_name_collision")
    def test_fuzzy_name_does_not_create_candidate(self):
        rows = [record("SRC-003", "A-1", "Kongasis"),
                record("SRC-020", "B-9", "Kongasi", namespace="county_government_register")]
        self.assertEqual(generate_candidates(rows), [])
    def test_same_source_not_compared(self):
        self.assertEqual(generate_candidates([record("SRC-003", "A-1", "Koinon"), record("SRC-003", "A-2", "Koinon")]), [])
    def test_duplicate_source_key_rejected(self):
        row = record("SRC-003", "A-1", "Koinon")
        with self.assertRaisesRegex(ReconciliationError, "duplicate"):
            generate_candidates([row, row])
    def test_missing_provenance_rejected(self):
        with self.assertRaises(ReconciliationError):
            generate_candidates([{"source_name": "Koinon"}])

if __name__ == "__main__":
    unittest.main()
