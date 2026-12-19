import unittest
from scripts.administrative_hierarchy_explorer import AdministrativeHierarchyExplorer, HierarchyExplorerError


def rec(ref, name, cls, parents=None, source="SRC-003", namespace="national_government_register",
        start="2010-01-01", end=None, status="source_verified"):
    return {
        "source_ref": source, "source_record_ref": ref, "source_name": name,
        "source_namespace": namespace, "record_classification": cls,
        "source_parent_refs": parents or [], "effective_from": start,
        "effective_to": end, "source_status": status,
    }


class AdministrativeHierarchyExplorerTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            rec("C-1", "Bomet County", "national_admin_county"),
            rec("SC-1", "Bomet Central", "national_admin_sub_county", ["C-1"]),
            rec("L-1", "Bomet Location", "national_admin_location", ["SC-1"]),
            rec("SL-1", "Example Sublocation", "national_admin_sub_location", ["L-1"]),
            rec("V-1", "Waigeri", "national_admin_village", ["SL-1"]),
            rec("EA-1", "EA 1", "census_enumeration_area", ["SL-1"], source="SRC-037",
                namespace="census_cartography"),
            rec("CW-1", "County Village Unit", "county_admin_village_unit", ["CW-2"],
                source="SRC-004", namespace="county_government_register"),
            rec("CW-2", "County Ward", "county_admin_ward", [],
                source="SRC-004", namespace="county_government_register"),
        ]
        self.explorer = AdministrativeHierarchyExplorer(self.records)

    def test_builds_explicit_national_administrative_tree(self):
        result = self.explorer.explore(source_ref="SRC-003", namespace="national_government_register")
        self.assertEqual(result["root_count"], 1)
        county = result["roots"][0]
        self.assertEqual(county["source_name"], "Bomet County")
        village = county["children"][0]["children"][0]["children"][0]["children"][0]
        self.assertEqual(village["source_name"], "Waigeri")
        self.assertFalse(result["identity_inferred"])

    def test_census_namespace_is_a_separate_view(self):
        result = self.explorer.explore(source_ref="SRC-037", namespace="census_cartography")
        self.assertEqual(result["roots"][0]["record_classification"], "census_enumeration_area")
        self.assertEqual(result["roots"][0]["source_name"], "EA 1")

    def test_county_government_tree_is_not_joined_to_national_tree(self):
        result = self.explorer.explore(source_ref="SRC-004", namespace="county_government_register")
        self.assertEqual(result["roots"][0]["source_name"], "County Ward")
        self.assertEqual(result["roots"][0]["children"][0]["source_name"], "County Village Unit")

    def test_explicit_root_limits_explorer_subtree(self):
        result = self.explorer.explore(source_ref="SRC-003", namespace="national_government_register",
                                       root_record_ref="SC-1")
        self.assertEqual(result["roots"][0]["source_name"], "Bomet Central")
        self.assertEqual(result["reachable_record_count"], 4)

    def test_missing_root_is_reported_without_fuzzy_lookup(self):
        result = self.explorer.explore(source_ref="SRC-003", namespace="national_government_register",
                                       root_record_ref="Bomet Central")
        self.assertEqual(result["root_count"], 0)
        self.assertEqual(result["requested_root_not_found"], "Bomet Central")

    def test_temporal_filter_marks_parent_outside_validity(self):
        records = [rec("P", "Parent", "national_admin_county", end="2015-12-31"),
                   rec("C", "Child", "national_admin_sub_county", ["P"], start="2010-01-01", end="2020-12-31")]
        explorer = AdministrativeHierarchyExplorer(records)
        result = explorer.explore(source_ref="SRC-003", namespace="national_government_register",
                                  as_of_date="2018-01-01")
        self.assertEqual(result["visible_record_count"], 1)
        self.assertEqual(result["unresolved_parent_references"][0]["status"], "parent_outside_time_window")

    def test_cross_namespace_parent_is_not_joined(self):
        records = [
            rec("P", "Census Sublocation Ref", "national_admin_sub_location", [],
                namespace="national_government_register"),
            rec("EA", "EA 1", "census_enumeration_area", ["P"], source="SRC-003",
                namespace="census_cartography"),
        ]
        explorer = AdministrativeHierarchyExplorer(records)
        result = explorer.explore(source_ref="SRC-003", namespace="census_cartography")
        self.assertEqual(result["root_count"], 1)
        self.assertEqual(result["unresolved_parent_references"][0]["status"],
                         "unresolved_cross_namespace_parent")

    def test_parent_outside_selected_time_window_is_reported(self):
        records = [
            rec("P", "Parent", "national_admin_county", end="2015-12-31"),
            rec("C", "Child", "national_admin_sub_county", ["P"],
                start="2010-01-01", end="2020-12-31"),
        ]
        result = AdministrativeHierarchyExplorer(records).explore(
            source_ref="SRC-003", namespace="national_government_register",
            as_of_date="2018-01-01")
        self.assertEqual(result["unresolved_parent_references"][0]["status"],
                         "parent_outside_time_window")

    def test_unresolved_parent_is_reported(self):
        explorer = AdministrativeHierarchyExplorer([rec("V", "Village", "national_admin_village", ["MISSING"])])
        result = explorer.explore(source_ref="SRC-003", namespace="national_government_register")
        self.assertEqual(result["unresolved_parent_references"][0]["status"], "unresolved_missing_parent")

    def test_incompatible_parent_direction_is_not_promoted_to_a_cycle(self):
        records = [rec("A", "A", "national_admin_county", ["B"]),
                   rec("B", "B", "national_admin_sub_county", ["A"])]
        explorer = AdministrativeHierarchyExplorer(records)
        result = explorer.explore(source_ref="SRC-003", namespace="national_government_register")
        self.assertEqual(result["unresolved_parent_references"][0]["status"],
                         "incompatible_parent_classification")
        self.assertFalse(result["identity_inferred"])

    def test_duplicate_source_key_rejected(self):
        with self.assertRaisesRegex(HierarchyExplorerError, "duplicate"):
            AdministrativeHierarchyExplorer([rec("A", "A", "national_admin_county"),
                                              rec("A", "A", "national_admin_county")])

    def test_invalid_effective_dates_rejected(self):
        with self.assertRaisesRegex(HierarchyExplorerError, "reversed"):
            AdministrativeHierarchyExplorer([rec("A", "A", "national_admin_county",
                                                  start="2020-01-01", end="2010-01-01")])

    def test_no_records_claimed_as_national_coverage(self):
        result = AdministrativeHierarchyExplorer([]).explore(
            source_ref="SRC-003", namespace="national_government_register")
        self.assertFalse(result["national_coverage_claimed"])
        self.assertEqual(result["visible_record_count"], 0)


if __name__ == "__main__":
    unittest.main()
