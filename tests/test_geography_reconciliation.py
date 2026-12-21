import unittest
from scripts.geography_reconciliation import ReconciliationError, generate_candidates, normalise_discovery_name


def record(source, ref, name, classification="national_admin_village",
           namespace="national_government_register", parents=None, aliases=None,
           start="2000-01-01", end="2030-01-01"):
    return {"source_ref": source, "source_record_ref": ref, "source_name": name,
            "record_classification": classification, "source_namespace": namespace,
            "source_parent_refs": parents or [], "source_aliases": aliases or [],
            "effective_from": start, "effective_to": end}


class GeographyReconciliationTests(unittest.TestCase):
    def test_normalisation_is_search_only(self):
        self.assertEqual(normalise_discovery_name("  KOINON—VILLAGE "), "koinon village")

    def test_same_class_shared_parent_and_overlapping_dates_priority(self):
        rows = [record("SRC-003", "A-1", "Koinon", parents=["LOC-1"]),
                record("SRC-020", "B-9", "KOINON", namespace="county_government_register", parents=["LOC-1"])]
        result = generate_candidates(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["discovery_tier"], "priority_review")
        self.assertEqual(result[0]["decision"], "human_review_required")
        self.assertFalse(result[0]["relationship_asserted"])
        self.assertFalse(result[0]["permanent_anwani_id_assigned"])
        self.assertIsNone(result[0]["probability_or_confidence_score"])

    def test_alias_match_is_discovery_only(self):
        rows = [record("SRC-003", "A-1", "Old Name", aliases=["Koinon"]),
                record("SRC-020", "B-9", "KOINON", namespace="county_government_register")]
        self.assertEqual(len(generate_candidates(rows)), 1)

    def test_different_classification_is_cautious_collision(self):
        rows = [record("SRC-003", "A-1", "Kapletundo"),
                record("SRC-002", "B-9", "Kapletundo", "electoral_ward", "electoral_register")]
        self.assertEqual(generate_candidates(rows)[0]["discovery_tier"], "cautious_review")

    def test_non_overlapping_dates_are_explicit_signal(self):
        rows = [record("SRC-003", "A-1", "Koinon", end="2000-12-31"),
                record("SRC-020", "B-9", "Koinon", namespace="county_government_register", start="2001-01-01")]
        result = generate_candidates(rows)[0]
        self.assertEqual(result["temporal_signal"], "non_overlapping_validity_periods")
        self.assertIn("non_overlapping_validity_periods", result["evidence_signals"])

    def test_missing_dates_are_not_assumed_infinite(self):
        rows = [record("SRC-003", "A-1", "Koinon", start=None, end=None),
                record("SRC-020", "B-9", "Koinon", namespace="county_government_register")]
        self.assertEqual(generate_candidates(rows)[0]["temporal_signal"], "temporal_evidence_incomplete")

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

    def test_invalid_alias_and_interval_rejected(self):
        with self.assertRaises(ReconciliationError):
            generate_candidates([record("SRC-003", "A-1", "Koinon", aliases="bad")])
        with self.assertRaises(ReconciliationError):
            generate_candidates([record("SRC-003", "A-1", "Koinon", end="1999-01-01")])

    def test_input_records_are_not_mutated(self):
        rows = [record("SRC-003", "A-1", "Koinon"), record("SRC-020", "B-9", "Koinon", namespace="county")]
        before = repr(rows)
        generate_candidates(rows)
        self.assertEqual(repr(rows), before)


if __name__ == "__main__":
    unittest.main()


    def test_compact_and_week_date_forms_are_rejected(self):
        for invalid in ("20260101", "2026-W01-1", "2026-1-01"):
            with self.subTest(value=invalid):
                rows = [record("SRC-003", "A-1", "Koinon", start=invalid),
                        record("SRC-020", "B-9", "Koinon", namespace="county_government_register")]
                with self.assertRaises(ReconciliationError):
                    generate_candidates(rows)
