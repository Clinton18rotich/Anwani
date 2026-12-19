import tempfile
import unittest
from pathlib import Path

from scripts.national_gazetteer_search import GazetteerSearchError, NationalGazetteerSearch


def record(source_ref, record_ref, name, namespace, classification, **extra):
    value = {
        "source_ref": source_ref, "source_record_ref": record_ref,
        "source_name": name, "source_namespace": namespace,
        "record_classification": classification, "source_status": "source_verified",
    }
    value.update(extra)
    return value


class NationalGazetteerSearchTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            record("SRC-003", "V-1", "Waigeri", "national_government_register",
                   "national_admin_village", aliases=["Waig eri"]),
            record("SRC-004", "CV-1", "Waigeri", "county_government_register",
                   "county_admin_village_unit"),
            record("SRC-037", "EA-1", "Waigeri Enumeration Area", "census_cartography",
                   "census_enumeration_area"),
            record("SRC-003", "V-2", "Waigeri East", "national_government_register",
                   "national_admin_village", source_status="transcribed_candidate"),
            record("SRC-004", "V-3", "Kongasis", "county_government_register",
                   "county_admin_village_unit", aliases=["Kongasi"]),
        ]
        self.searcher = NationalGazetteerSearch(self.records)

    def test_search_returns_multiple_source_identities_separately(self):
        result = self.searcher.search("Waigeri")
        self.assertEqual(result["total_matches"], 4)
        self.assertEqual({x["source_record"]["source_ref"] for x in result["results"]}, {"SRC-003", "SRC-004", "SRC-037"})
        self.assertTrue(all(not x["identity_assigned"] for x in result["results"]))

    def test_unicode_and_spacing_normalisation_is_search_only(self):
        result = self.searcher.search("  WAIGERI  ")
        self.assertEqual(result["total_matches"], 4)
        self.assertEqual(self.records[0]["source_name"], "Waigeri")

    def test_prefix_and_substring_are_labelled(self):
        prefix = self.searcher.search("Waigeri E")
        self.assertTrue(all(x["match"]["type"] == "prefix" for x in prefix["results"]))
        substring = self.searcher.search("Enumeration")
        self.assertEqual(substring["results"][0]["match"]["type"], "substring")

    def test_alias_search_preserves_original_source_name(self):
        result = self.searcher.search("Kongasi")
        self.assertEqual(result["results"][0]["source_record"]["source_name"], "Kongasis")
        self.assertEqual(result["results"][0]["match"]["type"], "exact")

    def test_namespace_filter_does_not_merge_census_and_village(self):
        result = self.searcher.search("Waigeri", namespaces=["census_cartography"])
        self.assertEqual(result["result_count"], 1)
        self.assertEqual(result["results"][0]["source_record"]["record_classification"], "census_enumeration_area")

    def test_classification_and_status_filters(self):
        result = self.searcher.search("Waigeri", classifications=["national_admin_village"],
                                      statuses=["transcribed_candidate"])
        self.assertEqual(result["result_count"], 1)
        self.assertEqual(result["results"][0]["source_record"]["source_record_ref"], "V-2")

    def test_limit_is_bounded_and_has_more(self):
        result = self.searcher.search("Waigeri", limit=2)
        self.assertEqual(result["result_count"], 2)
        self.assertEqual(result["total_matches"], 4)
        self.assertTrue(result["has_more"])

    def test_unknown_query_does_not_fuzzy_match(self):
        result = self.searcher.search("Wagery")
        self.assertEqual(result["result_count"], 0)
        self.assertFalse(result["fuzzy_matching_used"])

    def test_empty_query_and_invalid_filters_rejected(self):
        with self.assertRaises(GazetteerSearchError):
            self.searcher.search(" !!! ")
        with self.assertRaises(GazetteerSearchError):
            self.searcher.search("Waigeri", namespaces=[])

    def test_duplicate_source_keys_rejected(self):
        with self.assertRaisesRegex(GazetteerSearchError, "duplicate"):
            NationalGazetteerSearch(self.records + [dict(self.records[0])])

    def test_registry_file_loader(self):
        payload = '{"records": [{"source_ref":"SRC-003","source_record_ref":"V1","source_name":"Test","source_namespace":"national_government_register","record_classification":"national_admin_village"}]}'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(payload, encoding="utf-8")
            searcher = NationalGazetteerSearch.from_registry_file(path)
        self.assertEqual(searcher.search("test")["result_count"], 1)

    def test_result_does_not_expose_internal_search_fields(self):
        result = self.searcher.search("Waigeri")
        self.assertFalse(any("_normalised_names" in item["source_record"] for item in result["results"]))
        self.assertFalse(result["national_coverage_claimed"])


if __name__ == "__main__":
    unittest.main()
