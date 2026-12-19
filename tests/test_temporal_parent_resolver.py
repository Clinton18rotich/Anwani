import unittest
from scripts.temporal_parent_resolver import TemporalParentError, resolve_temporal_parent_references

def rec(ref, start, end, parents=None, source="SRC-003"):
    return {"source_ref": source, "source_record_ref": ref, "effective_from": start, "effective_to": end, "source_parent_refs": parents or []}

class TemporalParentResolverTests(unittest.TestCase):
    def test_parent_interval_covers_child_interval(self):
        rows = [rec("P", "2010-01-01", "2030-12-31"), rec("C", "2015-01-01", "2020-12-31", ["P"])]
        self.assertEqual(resolve_temporal_parent_references(rows)[0]["status"], "resolved_temporal_parent")
    def test_parent_expired_before_child_starts(self):
        rows = [rec("P", "2000-01-01", "2010-12-31"), rec("C", "2011-01-01", "2020-12-31", ["P"])]
        self.assertEqual(resolve_temporal_parent_references(rows)[0]["status"], "parent_not_valid_at_child_start")
    def test_partial_overlap_is_not_confirmed(self):
        rows = [rec("P", "2010-01-01", "2017-12-31"), rec("C", "2015-01-01", "2020-12-31", ["P"])]
        self.assertEqual(resolve_temporal_parent_references(rows)[0]["status"], "parent_validity_partial_overlap")
    def test_missing_dates_remain_unknown(self):
        rows = [rec("P", None, None), rec("C", "2015-01-01", "2020-12-31", ["P"])]
        self.assertEqual(resolve_temporal_parent_references(rows)[0]["status"], "temporal_validity_unknown")
    def test_missing_parent_is_not_inferred(self):
        self.assertEqual(resolve_temporal_parent_references([rec("C", "2015-01-01", "2020-12-31", ["P"])])[0]["status"], "unresolved_missing_parent")
    def test_duplicate_source_keys_rejected(self):
        with self.assertRaisesRegex(TemporalParentError, "duplicate"): resolve_temporal_parent_references([rec("P", "2010-01-01", "2020-01-01"), rec("P", "2010-01-01", "2020-01-01")])
    def test_invalid_interval_rejected(self):
        with self.assertRaisesRegex(TemporalParentError, "precedes"): resolve_temporal_parent_references([rec("P", "2020-01-01", "2010-01-01")])

if __name__ == "__main__": unittest.main()