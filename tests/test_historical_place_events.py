import json
import unittest
from pathlib import Path
from scripts.validate_historical_place_events import validate, HistoricalEventError
ROOT=Path(__file__).resolve().parents[1]
SOURCES=json.loads((ROOT/"data/metadata/sources.json").read_text(encoding="utf-8"))
BASE={"event_id":"AHE-TEST000001","event_type":"renamed","subject_place_ids":["ANW-PLACE000001"],"successor_place_ids":["ANW-PLACE000001"],"valid_from":"2020-01-01","valid_to":None,"recorded_at":"2026-12-19T10:00:00Z","status":"candidate","evidence_refs":["SRC-045"],"relationship_note":"Source-backed candidate rename; page and authority review pending."}
def doc(event): return {"policy":{"historical_events_loaded":1,"no_name_only_identity_matching":True,"no_unproven_successor_links":True,"preserve_valid_time_and_recorded_time":True,"source_evidence_required":True,"authoritative_confirmation_required_for_official_claims":True},"events":[event]}
class HistoricalPlaceEventTests(unittest.TestCase):
 def test_valid_rename_candidate(self): self.assertEqual(validate(doc(BASE),SOURCES)["events"],1)
 def test_split_requires_two_successors(self):
  e={**BASE,"event_type":"split"}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_merge_requires_multiple_predecessors_and_one_successor(self):
  e={**BASE,"event_type":"merged"}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_abolition_has_no_successor(self):
  e={**BASE,"event_type":"abolished"}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_rename_must_preserve_same_identity(self):
  e={**BASE,"successor_place_ids":["ANW-DIFFERENT00001"]}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_split_successors_must_be_new_identities(self):
  e={**BASE,"event_type":"split","successor_place_ids":["ANW-PLACE000001","ANW-PLACE000002"]}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_merge_successor_must_be_distinct(self):
  e={**BASE,"event_type":"merged","subject_place_ids":["ANW-PLACE000001","ANW-PLACE000002"],"successor_place_ids":["ANW-PLACE000001"]}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_unknown_source_rejected(self):
  e={**BASE,"evidence_refs":["SRC-999"]}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_validity_interval_cannot_run_backwards(self):
  e={**BASE,"valid_to":"2019-01-01"}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
 def test_authoritative_status_requires_review_role_and_timestamp(self):
  e={**BASE,"status":"authoritatively_confirmed","review_role":"KNBS data custodian"}
  with self.assertRaises(HistoricalEventError): validate(doc(e),SOURCES)
  e["reviewed_at"]="2026-12-19T11:00:00Z"
  self.assertEqual(validate(doc(e),SOURCES)["events"],1)
 def test_registry_can_grow_when_event_count_matches(self):
  d=doc(BASE)
  self.assertEqual(validate(d,SOURCES)["events"],1)
 def test_registry_event_count_must_match(self):
  d=doc(BASE); d["policy"]["historical_events_loaded"]=0
  with self.assertRaises(HistoricalEventError): validate(d,SOURCES)
 def test_empty_registry_does_not_claim_historical_coverage(self):
  d={"policy":{"historical_events_loaded":0,"no_name_only_identity_matching":True,"no_unproven_successor_links":True,"preserve_valid_time_and_recorded_time":True,"source_evidence_required":True,"authoritative_confirmation_required_for_official_claims":True},"events":[]}
  self.assertEqual(validate(d,SOURCES)["events"],0)
if __name__=="__main__": unittest.main()
