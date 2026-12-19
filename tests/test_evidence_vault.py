import unittest
from scripts.evidence_vault import (EvidenceVaultError, InMemoryEvidenceVault,
                                    validate_manifest, sha256_bytes)


def manifest(**overrides):
    row = {"evidence_id":"AEV-0001","evidence_type":"gazette_notice",
           "title":"County Gazette Notice 12","source_ref":"SRC-032",
           "source_record_ref":"NOTICE-12","sha256":"a"*64,
           "media_type":"application/pdf","byte_size":4096,
           "storage_ref":"private://evidence/AEV-0001",
           "privacy_class":"restricted","licence_status":"permission_required",
           "status":"submitted","captured_at":"2026-12-19T09:00:00Z",
           "submitted_by":"PRINCIPAL-1","evidence_location":"Page 4, paragraph 12"}
    row.update(overrides)
    return row


class EvidenceVaultTests(unittest.TestCase):
    def setUp(self): self.vault = InMemoryEvidenceVault({"SRC-032","SRC-047"})

    def test_register_preserves_manifest_and_returns_copy(self):
        result = self.vault.register(manifest())
        result["title"] = "changed"
        self.assertEqual(self.vault.get("AEV-0001")["title"], "County Gazette Notice 12")

    def test_duplicate_evidence_id_rejected(self):
        self.vault.register(manifest())
        with self.assertRaisesRegex(EvidenceVaultError, "already exists"):
            self.vault.register(manifest())

    def test_unknown_source_rejected(self):
        with self.assertRaisesRegex(EvidenceVaultError, "not registered"):
            validate_manifest(manifest(source_ref="SRC-999"), {"SRC-032"})

    def test_invalid_digest_rejected(self):
        with self.assertRaisesRegex(EvidenceVaultError, "SHA-256"):
            validate_manifest(manifest(sha256="not-a-hash"))

    def test_naive_timestamp_rejected(self):
        with self.assertRaisesRegex(EvidenceVaultError, "timezone"):
            validate_manifest(manifest(captured_at="2026-12-19T09:00:00"))

    def test_restricted_evidence_cannot_have_public_url(self):
        with self.assertRaisesRegex(EvidenceVaultError, "public URL"):
            validate_manifest(manifest(public_url="https://example.test/file.pdf"))

    def test_unknown_licence_cannot_be_redistributed(self):
        with self.assertRaisesRegex(EvidenceVaultError, "does not permit"):
            validate_manifest(manifest(licence_status="unknown",redistribution_enabled=True))

    def test_manifest_cannot_skip_initial_review_stages(self):
        with self.assertRaisesRegex(EvidenceVaultError, "initial evidence status"):
            validate_manifest(manifest(status="accepted"))

    def test_supersession_keeps_prior_record(self):
        self.vault.register(manifest())
        newer = manifest(evidence_id="AEV-0002",supersedes_evidence_id="AEV-0001",
                         sha256="b"*64)
        self.vault.register(newer)
        self.assertIsNotNone(self.vault.get("AEV-0001"))
        self.assertEqual(self.vault.get("AEV-0002")["supersedes_evidence_id"],"AEV-0001")

    def test_review_history_is_append_only(self):
        self.vault.register(manifest())
        self.vault.record_review("AEV-0001","quarantined","SYSTEM:INGEST",
                                 "File placed in quarantine for scanning.","2026-12-19T09:30:00Z")
        self.vault.record_review("AEV-0001","reviewed","REVIEWER-1",
                                 "Initial source inspection completed.","2026-12-19T09:45:00Z")
        self.vault.record_review("AEV-0001","disputed","REVIEWER-1",
                                 "Source scan is incomplete.","2026-12-19T10:00:00Z")
        self.vault.record_review("AEV-0001","accepted","REVIEWER-2",
                                 "Independent full copy was checked.","2026-12-19T11:00:00Z")
        self.assertEqual([e["status"] for e in self.vault.events("AEV-0001") if "status" in e],
                         ["quarantined","reviewed","disputed","accepted"])

    def test_review_timestamp_cannot_move_backwards(self):
        self.vault.register(manifest())
        self.vault.record_review("AEV-0001","quarantined","SYSTEM:INGEST",
                                 "File placed in quarantine for scanning.","2026-12-19T09:30:00Z")
        self.vault.record_review("AEV-0001","reviewed","REVIEWER-1",
                                 "Initial inspection completed.","2026-12-19T10:00:00Z")
        with self.assertRaisesRegex(EvidenceVaultError, "move backwards"):
            self.vault.record_review("AEV-0001","rejected","REVIEWER-2",
                                     "Evidence is not authentic.","2026-12-19T09:00:00Z")

    def test_evidence_cannot_skip_quarantine_review(self):
        self.vault.register(manifest())
        with self.assertRaisesRegex(EvidenceVaultError,"invalid evidence status transition"):
            self.vault.record_review("AEV-0001","accepted","REVIEWER-1",
                                     "Attempt to skip review stage.","2026-12-19T10:00:00Z")

    def test_sha256_helper(self):
        self.assertEqual(sha256_bytes(b"abc"),
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


if __name__ == "__main__": unittest.main()
