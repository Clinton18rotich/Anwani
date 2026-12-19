import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class KnbsVillageCrosswalkEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads((ROOT / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        cls.sources = {r["source_id"]: r for r in rows}
        cls.doc = (ROOT / "docs/operations/knbs-village-crosswalk-and-precision-evidence.md").read_text(encoding="utf-8")

    def test_parliamentary_record_and_precision_source_registered(self):
        self.assertIn("SRC-045", self.sources)
        self.assertIn("SRC-046", self.sources)
        self.assertEqual(self.sources["SRC-045"]["source_type"], "official_joint_parliamentary_committee_report_recording_knbs_submission")

    def test_village_and_ea_are_separate_feature_types(self):
        self.assertIn("VILLAGE", self.doc)
        self.assertIn("ENUMERATION_AREA", self.doc)
        self.assertIn("never assume a one-to-one mapping", self.doc)

    def test_gps_precision_is_not_overclaimed(self):
        self.assertIn("±5 metres", self.sources["SRC-046"]["notes"])
        self.assertIn("not a blanket guarantee", self.doc)

    def test_household_gps_points_excluded(self):
        self.assertIn("exact household GPS points", self.doc)
        self.assertIn("Never expose confidential census household data", self.doc)


if __name__ == "__main__":
    unittest.main()
