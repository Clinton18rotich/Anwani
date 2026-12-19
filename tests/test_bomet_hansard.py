import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BometHansardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads((ROOT / "data/metadata/sources.json").read_text(encoding="utf-8"))["sources"]
        cls.source = next(row for row in rows if row["source_id"] == "SRC-035")
        cls.doc = (ROOT / "docs/operations/bomet-2014-legislative-history.md").read_text(encoding="utf-8")

    def test_hansard_is_primary_legislative_history(self):
        self.assertEqual(self.source["source_type"], "primary_legislative_hansard")
        self.assertEqual(self.source["publication_date"], "2014-05-08")

    def test_debate_not_misrepresented_as_final_law(self):
        self.assertIn("not by itself the final enacted text", self.source["notes"])
        self.assertIn("does **not** prove", self.doc)

    def test_national_and_county_namespaces_remain_separate(self):
        self.assertIn("separate namespaces", self.doc)
        self.assertIn("Do not infer that a village is a child", self.doc)


if __name__ == "__main__":
    unittest.main()
