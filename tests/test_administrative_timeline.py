import unittest
from scripts.administrative_timeline import AdministrativeTimelineError, build_administrative_timeline

PID="ANW-PLACE00000001"
def event(status="authoritatively_confirmed"):
    return {"event_id":"AHE-TEST000001","event_type":"renamed","subject_place_ids":[PID],
            "successor_place_ids":[PID],"valid_from":"2000-01-01","valid_to":None,
            "recorded_at":"2026-01-01T10:00:00Z","status":status,"evidence_refs":["SRC-045"]}
def boundary():
    return {"observation_id":"ABO-TEST000001","place_id":PID,"current_valid_from":"2010-01-01",
            "recorded_at":"2026-02-01T10:00:00Z","classification":"possible_boundary_adjustment",
            "previous_source_ref":"SRC-001","current_source_ref":"SRC-002",
            "metrics":{"intersection_over_union":0.91}}
def version():
    return {"place_id":PID,"version_ref":"v1","version":1,"place_class":"settlement",
            "lifecycle_status":"active","verification_status":"candidate",
            "valid_from":"1990-01-01","recorded_at":"2026-01-02T10:00:00Z","source_refs":["SRC-001"]}
def classification(namespace):
    return {"assertion_id":"AC-001","place_id":PID,"namespace":namespace,
            "classification":"village","source_ref":"SRC-001","source_record_ref":"register:row1",
            "valid_from":"1990-01-01","recorded_at":"2026-01-03T10:00:00Z","status":"candidate"}

class AdministrativeTimelineTests(unittest.TestCase):
    def test_combines_streams_without_collapsing_types(self):
        result=build_administrative_timeline(PID,historical_events=[event()],boundary_observations=[boundary()],
                                             place_versions=[version()],
                                             source_classifications=[classification("national_administrative")])
        self.assertEqual(result["timeline_count"],4)
        self.assertEqual({x["kind"] for x in result["timeline"]},
                         {"historical_identity_event","spatial_boundary_observation",
                          "place_record_version","administrative_classification_assertion"})
        self.assertFalse(result["source_namespaces_merged"])
    def test_census_ea_remains_distinct(self):
        result=build_administrative_timeline(PID,source_classifications=[classification("census_enumeration_area")])
        item=result["timeline"][0]
        self.assertTrue(item["is_census_enumeration_area"])
        self.assertFalse(item["is_village_assertion"])
        self.assertFalse(result["census_ea_treated_as_village"])
    def test_non_authoritative_events_excluded_by_default(self):
        result=build_administrative_timeline(PID,historical_events=[event("candidate")])
        self.assertEqual(result["timeline_count"],0)
    def test_non_authoritative_events_can_be_requested(self):
        result=build_administrative_timeline(PID,historical_events=[event("candidate")],include_non_authoritative=True)
        self.assertEqual(result["timeline_count"],1)
    def test_known_as_of_hides_later_recording(self):
        result=build_administrative_timeline(PID,historical_events=[event()],known_as_of="2025-01-01T00:00:00Z")
        self.assertEqual(result["timeline_count"],0)
    def test_as_of_date_hides_future_validity(self):
        result=build_administrative_timeline(PID,boundary_observations=[boundary()],as_of_date="2005-01-01")
        self.assertEqual(result["timeline_count"],0)
    def test_as_of_date_respects_valid_to_for_each_evidence_stream(self):
        ended_event=event()
        ended_event["valid_to"]="2005-12-31"
        ended_boundary={**boundary(),"current_valid_to":"2008-12-31"}
        ended_version={**version(),"valid_to":"2009-12-31"}
        ended_classification={**classification("national_administrative"),"valid_to":"2007-12-31"}
        result=build_administrative_timeline(
            PID,historical_events=[ended_event],boundary_observations=[ended_boundary],
            place_versions=[ended_version],source_classifications=[ended_classification],
            as_of_date="2010-01-01")
        self.assertEqual(result["timeline_count"],0)

    def test_as_of_date_includes_evidence_inside_validity_interval(self):
        ended_event=event()
        ended_event["valid_to"]="2015-12-31"
        result=build_administrative_timeline(PID,historical_events=[ended_event],as_of_date="2010-01-01")
        self.assertEqual(result["timeline_count"],1)

    def test_reversed_classification_validity_is_rejected(self):
        bad={**classification("national_administrative"),"valid_from":"2020-01-01","valid_to":"2019-12-31"}
        with self.assertRaises(AdministrativeTimelineError):
            build_administrative_timeline(PID,source_classifications=[bad])

    def test_unknown_classification_namespace_rejected(self):
        with self.assertRaises(AdministrativeTimelineError):
            build_administrative_timeline(PID,source_classifications=[classification("village")])
    def test_bad_recorded_time_rejected(self):
        bad=event(); bad["recorded_at"]="2026-01-01T10:00:00"
        with self.assertRaises(AdministrativeTimelineError):
            build_administrative_timeline(PID,historical_events=[bad])
    def test_other_place_records_ignored(self):
        other={**event(),"subject_place_ids":["ANW-PLACE00000002"],"successor_place_ids":["ANW-PLACE00000002"]}
        self.assertEqual(build_administrative_timeline(PID,historical_events=[other])["timeline_count"],0)

if __name__=="__main__": unittest.main()
