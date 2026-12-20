import unittest
from scripts.evidence_vault_repository_postgres import PostgresEvidenceVaultRepository


class Cursor:
    def __init__(self,conn): self.conn=conn
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def execute(self,q,p=None): self.conn.calls.append((" ".join(q.split()),p))
    def fetchall(self): return []


class Connection:
    def __init__(self): self.calls=[]; self.committed=False
    def __enter__(self): return self
    def __exit__(self,typ,*args): self.committed=typ is None; return False
    def cursor(self): return Cursor(self)


class EvidenceRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.conn=Connection()
        self.repo=PostgresEvidenceVaultRepository(lambda:self.conn)

    def test_register_is_parameterised_and_persists_digest(self):
        item={"evidence_id":"AEV-1","evidence_type":"gazette_notice","title":"Notice",
              "source_ref":"SRC-032","source_record_ref":"N-1","sha256":"a"*64,
              "media_type":"application/pdf","byte_size":200,"storage_ref":"private://x",
              "privacy_class":"restricted","licence_status":"permission_required",
              "status":"submitted","captured_at":"2026-12-19T09:00:00Z",
              "submitted_by":"P-1","evidence_location":"Page 2"}
        self.repo.register(item)
        q,p=self.conn.calls[0]
        self.assertIn("INSERT INTO kg_place.evidence_objects",q)
        self.assertEqual(p[5],"a"*64)
        self.assertTrue(self.conn.committed)

    def test_event_metadata_is_json_parameter(self):
        self.repo.append_event({"event_id":"AEVE-1","evidence_id":"AEV-1",
            "event_type":"accessed","actor_principal_ref":"P-1",
            "purpose":"Review of village boundary source.",
            "recorded_at":"2026-12-19T09:00:00Z",
            "event_metadata":{"case_ref":"CASE-1"}})
        q,p=self.conn.calls[0]
        self.assertIn("%s::jsonb",q)
        self.assertIn('"case_ref": "CASE-1"',p[-1])

    def test_pipeline_audit_event_adapter(self):
        self.repo.record_event("AEV-1","integrity_checked","SYSTEM:SCANNER",
            "Malware and file integrity scan.","2026-12-19T09:00:00Z",{"verdict":"clean"})
        q,p=self.conn.calls[0]
        self.assertEqual(p[2],"integrity_checked")
        self.assertIn('"verdict": "clean"',p[-1])

    def test_pipeline_review_adapter(self):
        self.repo.record_review("AEV-1","reviewed","SYSTEM:SCANNER",
            "Automated malware scan completed cleanly.","2026-12-19T09:00:00Z")
        q,p=self.conn.calls[0]
        self.assertEqual(p[2],"status_changed")
        self.assertEqual(p[3],"reviewed")

    def test_event_history_is_bounded_and_ordered(self):
        with self.assertRaisesRegex(ValueError,"between 1 and 500"):
            self.repo.list_events("AEV-1",501)
        self.repo.list_events("AEV-1",10)
        self.assertIn("ORDER BY recorded_at,event_id",self.conn.calls[-1][0])
        self.assertEqual(self.conn.calls[-1][1],("AEV-1",10))


if __name__=="__main__": unittest.main()
