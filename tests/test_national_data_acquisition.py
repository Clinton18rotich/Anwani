import hashlib
import unittest
from scripts.national_data_acquisition import (
    AcquisitionError, validate_request, validate_package, verify_package_bytes, validate_all
)

SOURCES={"SRC-003","SRC-004","SRC-009"}
BASE={
 "request_id":"ANW-REQ-KNBS-2019","source_ref":"SRC-009",
 "custodian":"Kenya National Bureau of Statistics",
 "target_dataset":"privacy-screened village gazetteer and crosswalk",
 "request_type":"formal_data_access_request",
 "requested_data_classes":["village_gazetteer","census_village_reference","boundary_geometry","crosswalk"],
 "status":"ready_for_ingestion",
 "personal_data_exclusions":["household_names","national_id_numbers","personal_phone_numbers",
  "household_questionnaires","identifiable_household_coordinates","personal_elder_records","payment_details"],
 "submitted_at":"2026-12-01T09:00:00Z","response_at":"2026-12-10T12:00:00Z",
 "licence_status":"redistribution_permitted","custodian_release_ref":"KNBS-RELEASE-001"
}

class AcquisitionTests(unittest.TestCase):
 def test_repository_acquisition_ledger_is_valid_and_planning_only(self):
  result=validate_all()
  self.assertEqual(result["requests"],4)
  self.assertEqual(result["packages"],0)
  self.assertFalse(result["external_requests_sent"])
 def test_valid_ready_request(self):
  self.assertEqual(validate_request(BASE,SOURCES)["status"],"ready_for_ingestion")
 def test_unregistered_source_rejected(self):
  row={**BASE,"source_ref":"SRC-999"}
  with self.assertRaisesRegex(AcquisitionError,"not registered"): validate_request(row,SOURCES)
 def test_ready_requires_response_and_permission(self):
  row={**BASE,"response_at":None}
  with self.assertRaisesRegex(AcquisitionError,"response_at"): validate_request(row,SOURCES)
  row={**BASE,"licence_status":"unknown","custodian_release_ref":None}
  with self.assertRaisesRegex(AcquisitionError,"written permission"): validate_request(row,SOURCES)
 def test_personal_data_exclusions_are_explicit(self):
  row={**BASE,"personal_data_exclusions":["household_names","phonebook"]}
  with self.assertRaisesRegex(AcquisitionError,"exclusions"): validate_request(row,SOURCES)
 def test_request_status_does_not_claim_submission_without_timestamp(self):
  row={**BASE,"status":"submitted","submitted_at":None}
  with self.assertRaisesRegex(AcquisitionError,"submitted_at"): validate_request(row,SOURCES)
 def test_package_integrity_and_privacy(self):
  data=b"official source package"
  package={"package_id":"ANW-PKG-KNBS-2019","request_id":BASE["request_id"],
   "source_ref":"SRC-009","source_record_set":"KNBS village frame release",
   "sha256":hashlib.sha256(data).hexdigest(),"byte_size":len(data),
   "media_type":"application/zip","received_at":"2026-12-11T10:00:00Z",
   "storage_ref":"private://an wani/knbs-2019".replace(" ",""),
   "licence_status":"redistribution_permitted","privacy_assessment":"personal_data_excluded",
   "custodian_release_ref":"KNBS-RELEASE-001","detected_data_classes":[]}
  validate_package(package,SOURCES,{BASE["request_id"]})
  self.assertEqual(verify_package_bytes(package,data)["integrity"],"verified")
 def test_tampered_package_rejected(self):
  data=b"changed"
  package={"package_id":"ANW-PKG-KNBS-2019","request_id":BASE["request_id"],
   "source_ref":"SRC-009","source_record_set":"release","sha256":"a"*64,
   "byte_size":len(data),"media_type":"application/zip",
   "received_at":"2026-12-11T10:00:00Z","storage_ref":"private://knbs/package",
   "licence_status":"redistribution_permitted","privacy_assessment":"personal_data_excluded",
   "custodian_release_ref":"KNBS-RELEASE-001"}
  with self.assertRaisesRegex(AcquisitionError,"SHA-256"): verify_package_bytes(package,data)
 def test_household_data_is_rejected(self):
  package={"package_id":"ANW-PKG-KNBS-2019","request_id":BASE["request_id"],
   "source_ref":"SRC-009","source_record_set":"release","sha256":"a"*64,
   "byte_size":0,"media_type":"application/zip","received_at":"2026-12-11T10:00:00Z",
   "storage_ref":"private://knbs/package","licence_status":"redistribution_permitted",
   "privacy_assessment":"personal_data_excluded","custodian_release_ref":"KNBS-RELEASE-001",
   "detected_data_classes":["identifiable_household_coordinates"]}
  with self.assertRaisesRegex(AcquisitionError,"prohibited personal-data"): validate_package(package,SOURCES,{BASE["request_id"]})
 def test_reference_only_does_not_allow_redistribution(self):
  package={"package_id":"ANW-PKG-KNBS-2019","request_id":BASE["request_id"],
   "source_ref":"SRC-009","source_record_set":"release","sha256":"a"*64,
   "byte_size":0,"media_type":"application/zip","received_at":"2026-12-11T10:00:00Z",
   "storage_ref":"private://knbs/package","licence_status":"reference_only",
   "privacy_assessment":"public_source_reviewed","custodian_release_ref":"KNBS-RELEASE-001",
   "redistribution_enabled":True}
  with self.assertRaisesRegex(AcquisitionError,"does not permit redistribution"): validate_package(package,SOURCES,{BASE["request_id"]})
if __name__=="__main__": unittest.main()
