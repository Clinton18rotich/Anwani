import unittest
from scripts.boundary_group_comparison import BoundaryGroupComparisonError, compare_boundary_groups

def polygon(x0,x1,y0=-1,y1=-2):
    return {"type":"Polygon","coordinates":[[[x0,y0],[x1,y0],[x1,y1],[x0,y1],[x0,y0]]]}
def item(place,ref,geom,source):
    return {"place_id":place,"version_ref":ref,"source_ref":source,"source_record_ref":ref+":row","valid_from":"2020-01-01","geometry":geom}
def call(old,new):
    return compare_boundary_groups(old,new,projected_crs="EPSG:32737",recorded_at="2026-12-19T12:00:00Z")

class BoundaryGroupComparisonTests(unittest.TestCase):
    def test_split_candidate_complete_partition(self):
        old=[item("ANW-OLD-00000001","old",polygon(36,37),"SRC-OLD")]
        new=[item("ANW-NEW-00000001","n1",polygon(36,36.5),"SRC-NEW"),item("ANW-NEW-00000002","n2",polygon(36.5,37),"SRC-NEW")]
        result=call(old,new)
        self.assertEqual(result["candidate_change_type"],"possible_split")
        self.assertAlmostEqual(result["previous_coverage_by_current"],1,places=4)
        self.assertAlmostEqual(result["uncovered_previous_area_m2"],0,places=4)
        self.assertAlmostEqual(result["overlap_within_current_group_m2"],0,places=4)
        self.assertIsNone(result["identity_decision"])
        self.assertFalse(result["historical_event_created"])
    def test_split_gap_reported(self):
        old=[item("ANW-OLD-00000001","old",polygon(36,37),"SRC-OLD")]
        new=[item("ANW-NEW-00000001","n1",polygon(36,36.4),"SRC-NEW"),item("ANW-NEW-00000002","n2",polygon(36.6,37),"SRC-NEW")]
        self.assertGreater(call(old,new)["uncovered_previous_area_m2"],0)
    def test_split_overlap_reported(self):
        old=[item("ANW-OLD-00000001","old",polygon(36,37),"SRC-OLD")]
        new=[item("ANW-NEW-00000001","n1",polygon(36,36.6),"SRC-NEW"),item("ANW-NEW-00000002","n2",polygon(36.5,37),"SRC-NEW")]
        self.assertGreater(call(old,new)["overlap_within_current_group_m2"],0)
    def test_merger_candidate(self):
        old=[item("ANW-OLD-00000001","o1",polygon(36,36.5),"SRC-OLD"),item("ANW-OLD-00000002","o2",polygon(36.5,37),"SRC-OLD")]
        new=[item("ANW-NEW-00000001","new",polygon(36,37),"SRC-NEW")]
        result=call(old,new)
        self.assertEqual(result["candidate_change_type"],"possible_merger")
        self.assertAlmostEqual(result["current_coverage_by_previous"],1,places=4)
    def test_duplicate_source_record_rejected(self):
        one=item("ANW-OLD-00000001","same",polygon(36,37),"SRC")
        two=item("ANW-NEW-00000001","same",polygon(36,36.5),"SRC")
        with self.assertRaises(BoundaryGroupComparisonError):
            call([one],[two,item("ANW-NEW-00000002","n2",polygon(36.5,37),"SRC2")])
    def test_many_to_many_rejected(self):
        old=[item("ANW-OLD-00000001","o1",polygon(36,36.5),"S1"),item("ANW-OLD-00000002","o2",polygon(36.5,37),"S2")]
        new=[item("ANW-NEW-00000001","n1",polygon(36,36.5),"S3"),item("ANW-NEW-00000002","n2",polygon(36.5,37),"S4")]
        with self.assertRaises(BoundaryGroupComparisonError): call(old,new)
    def test_naive_timestamp_rejected(self):
        old=[item("ANW-OLD-00000001","o",polygon(36,37),"S1")]
        new=[item("ANW-NEW-00000001","n1",polygon(36,36.5),"S2"),item("ANW-NEW-00000002","n2",polygon(36.5,37),"S3")]
        with self.assertRaises(BoundaryGroupComparisonError):
            compare_boundary_groups(old,new,projected_crs="EPSG:32737",recorded_at="2026-12-19T12:00:00")
if __name__=="__main__": unittest.main()
