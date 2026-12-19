import copy
import unittest

from scripts.validate_county_data import (
    DataQualityError,
    load_json,
    validate_county_codes,
    validate_county_register,
    ROOT,
)


class CountyDataValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.counties_doc = load_json(ROOT / "data/master/counties.json")
        cls.codes_doc = load_json(ROOT / "data/master/county-codes.json")
        cls.sources_doc = load_json(ROOT / "data/metadata/sources.json")

    def test_current_county_and_code_registers_pass(self):
        counties = validate_county_register(self.counties_doc, self.sources_doc)
        validate_county_codes(self.codes_doc, counties, self.sources_doc)
        self.assertEqual(len(counties), 47)

    def test_rejects_missing_county(self):
        document = copy.deepcopy(self.counties_doc)
        document["counties"].pop()
        with self.assertRaisesRegex(DataQualityError, "exactly 47"):
            validate_county_register(document, self.sources_doc)

    def test_rejects_duplicate_stable_identifier(self):
        document = copy.deepcopy(self.counties_doc)
        document["counties"][1]["county_id"] = document["counties"][0]["county_id"]
        with self.assertRaisesRegex(DataQualityError, "duplicate county_id"):
            validate_county_register(document, self.sources_doc)

    def test_rejects_unknown_source_reference(self):
        document = copy.deepcopy(self.counties_doc)
        document["counties"][0]["source_refs"] = ["SRC-NOT-REGISTERED"]
        with self.assertRaisesRegex(DataQualityError, "unknown source"):
            validate_county_register(document, self.sources_doc)

    def test_rejects_code_mapped_to_wrong_county_order(self):
        counties = validate_county_register(self.counties_doc, self.sources_doc)
        document = copy.deepcopy(self.codes_doc)
        document["records"][0]["constitutional_order"] = 2
        with self.assertRaisesRegex(DataQualityError, "does not match county register"):
            validate_county_codes(document, counties, self.sources_doc)

    def test_rejects_lost_leading_zero_in_code(self):
        counties = validate_county_register(self.counties_doc, self.sources_doc)
        document = copy.deepcopy(self.codes_doc)
        document["records"][0]["published_three_digit_representation"] = "1"
        with self.assertRaisesRegex(DataQualityError, "three-digit representation"):
            validate_county_codes(document, counties, self.sources_doc)

    def test_rejects_unknown_code_source(self):
        counties = validate_county_register(self.counties_doc, self.sources_doc)
        document = copy.deepcopy(self.codes_doc)
        document["records"][0]["two_digit_source_refs"] = ["SRC-UNKNOWN"]
        with self.assertRaisesRegex(DataQualityError, "unknown source"):
            validate_county_codes(document, counties, self.sources_doc)


if __name__ == "__main__":
    unittest.main()
