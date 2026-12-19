import hashlib
import unittest
from datetime import datetime, timezone
from scripts.evidence_vault import InMemoryEvidenceVault
from scripts.evidence_ingestion import EvidenceIngestionError, EvidenceIngestionPipeline


def manifest(data, **overrides):
    row={"evidence_id":"AEV-INGEST-1","evidence_type":"gazette_notice",
         "title":"Gazette notice","source_ref":"SRC-032","source_record_ref":"NOTICE-1",
         "sha256":hashlib.sha256(data).hexdigest(),"media_type":"application/pdf",
         "byte_size":len(data),"storage_ref":"private://quarantine/AEV-INGEST-1",
         "privacy_class":"restricted","licence_status":"permission_required",
         "status":"submitted","captured_at":"2026-12-19T08:00:00Z",
         "submitted_by":"PRINCIPAL-1","evidence_location":"Page 1"}
    row.update(overrides); return row


class Scanner:
    def __init__(self, verdict="clean", wrong_digest=False): self.verdict=verdict; self.wrong_digest=wrong_digest
    def scan(self,data):
        digest=hashlib.sha256(data).hexdigest()
        return {"verdict":self.verdict,"sha256":"0"*64 if self.wrong_digest else digest,
                "engine":"TestScanner/1"}


class Extractor:
    def extract(self,data):
        return [{"page":1,"text":"Village boundary schedule, entry 14.","confidence":0.97}]


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.data=b"%PDF-1.7 sample"
        self.vault=InMemoryEvidenceVault({"SRC-032"})
        self.now=lambda: datetime(2026,12,19,10,0,tzinfo=timezone.utc)

    def test_clean_scan_allows_ocr_candidate_but_not_verification(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(),Extractor(),self.now)
        result=pipeline.ingest(manifest(self.data),self.data,extract_text=True)
        self.assertEqual(result["scan_verdict"],"clean")
        self.assertEqual(result["ocr_status"],"completed")
        self.assertEqual(result["extraction_candidates"][0]["status"],"unverified_candidate")
        self.assertEqual(self.vault.get("AEV-INGEST-1")["status"],"reviewed")

    def test_scan_attestation_is_audited_without_storing_extracted_text(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(),Extractor(),self.now)
        pipeline.ingest(manifest(self.data),self.data,extract_text=True)
        audit=[event for event in self.vault.events("AEV-INGEST-1") if event.get("event_type")=="integrity_checked"]
        self.assertEqual(len(audit),1)
        self.assertEqual(audit[0]["metadata"]["verdict"],"clean")
        self.assertNotIn("text",audit[0]["metadata"])

    def test_infected_content_is_rejected_and_not_ocr_processed(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner("infected"),Extractor(),self.now)
        result=pipeline.ingest(manifest(self.data),self.data,extract_text=True)
        self.assertEqual(result["ocr_status"],"blocked_malware")
        self.assertEqual(result["extraction_candidates"],[])
        self.assertEqual(self.vault.get("AEV-INGEST-1")["status"],"rejected")

    def test_scan_error_leaves_evidence_quarantined(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner("error"),Extractor(),self.now)
        result=pipeline.ingest(manifest(self.data),self.data)
        self.assertEqual(result["ocr_status"],"blocked_scan_error")
        self.assertEqual(self.vault.get("AEV-INGEST-1")["status"],"quarantined")

    def test_digest_mismatch_rejected_before_registration(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(),Extractor(),self.now)
        with self.assertRaisesRegex(EvidenceIngestionError,"SHA-256"):
            pipeline.ingest(manifest(self.data,sha256="a"*64),self.data)
        self.assertIsNone(self.vault.get("AEV-INGEST-1"))

    def test_scanner_attestation_must_match_digest(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(wrong_digest=True),Extractor(),self.now)
        with self.assertRaisesRegex(EvidenceIngestionError,"attestation digest"):
            pipeline.ingest(manifest(self.data),self.data)
        self.assertEqual(self.vault.get("AEV-INGEST-1")["status"],"quarantined")

    def test_ocr_failure_does_not_upgrade_evidence(self):
        class Broken:
            def extract(self,data): raise RuntimeError("OCR down")
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(),Broken(),self.now)
        result=pipeline.ingest(manifest(self.data),self.data,extract_text=True)
        self.assertEqual(result["ocr_status"],"failed")
        self.assertEqual(self.vault.get("AEV-INGEST-1")["status"],"reviewed")

    def test_size_limit_checked_before_registration(self):
        pipeline=EvidenceIngestionPipeline(self.vault,Scanner(),max_bytes=3)
        with self.assertRaisesRegex(EvidenceIngestionError,"size limit"):
            pipeline.ingest(manifest(self.data),self.data)
        self.assertIsNone(self.vault.get("AEV-INGEST-1"))


if __name__=="__main__": unittest.main()
