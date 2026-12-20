import unittest
from scripts.administrative_parent_resolver import ParentResolutionError, resolve_parent_references

def row(ref, cls, parents=None, source="SRC-003"):
    return {"source_ref": source, "source_record_ref": ref, "record_classification": cls, "source_parent_refs": parents or []}

class AdministrativeParentResolverTests(unittest.TestCase):
    def test_resolves_explicit_parent_in_same_source(self):
        rows = [row("COUNTY-1", "national_admin_county"), row("SC-1", "national_admin_sub_county", ["COUNTY-1"])]
        result = resolve_parent_references(rows)
        self.assertEqual(result[0]["status"], "resolved_source_parent")
        self.assertFalse(result[0]["identity_equivalence_asserted"])
    def test_missing_parent_remains_unresolved(self):
        self.assertEqual(resolve_parent_references([row("V-1", "national_admin_village", ["SL-404"])])[0]["status"], "unresolved_missing_parent")
    def test_incompatible_parent_is_flagged(self):
        rows = [row("W-1", "electoral_ward", ["V-1"]), row("V-1", "national_admin_village")]
        self.assertEqual(resolve_parent_references(rows)[0]["status"], "incompatible_parent_classification")
    def test_parent_from_another_source_is_not_used(self):
        rows = [row("CHILD", "national_admin_sub_county", ["PARENT"], "SRC-003"), row("PARENT", "national_admin_county", source="SRC-004")]
        self.assertEqual(resolve_parent_references(rows)[0]["status"], "unresolved_missing_parent")
    def test_census_ea_parent_does_not_create_village_identity(self):
        rows = [row("SL-1", "national_admin_sub_location", source="SRC-009"), row("EA-1", "census_enumeration_area", ["SL-1"], "SRC-009")]
        result = resolve_parent_references(rows)
        self.assertEqual(result[0]["status"], "resolved_source_parent")
        self.assertFalse(result[0]["identity_equivalence_asserted"])
    def test_duplicate_source_key_rejected(self):
        with self.assertRaisesRegex(ParentResolutionError, "duplicate"): resolve_parent_references([row("X", "national_admin_county"), row("X", "national_admin_county")])
    def test_unknown_classification_rejected(self):
        with self.assertRaisesRegex(ParentResolutionError, "unsupported"): resolve_parent_references([row("X", "unknown")])

if __name__ == "__main__": unittest.main()