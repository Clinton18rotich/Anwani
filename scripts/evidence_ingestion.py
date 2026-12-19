"""Controlled evidence ingestion orchestration.

This module accepts bytes supplied by a trusted private-storage adapter. It
does not implement HTTP uploads, object storage, malware scanning or OCR.
Scanner and OCR implementations must be injected by the deployment.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import re

from scripts.evidence_vault import EvidenceVaultError, validate_manifest


class EvidenceIngestionError(ValueError):
    pass


class EvidenceIngestionPipeline:
    def __init__(self, vault, scanner, extractor=None, clock=None,
                 max_bytes=25 * 1024 * 1024):
        if vault is None or scanner is None:
            raise TypeError("vault and malware scanner are required")
        if not callable(getattr(scanner, "scan", None)):
            raise TypeError("scanner must implement scan(bytes)")
        if extractor is not None and not callable(getattr(extractor, "extract", None)):
            raise TypeError("extractor must implement extract(bytes)")
        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self.vault, self.scanner, self.extractor = vault, scanner, extractor
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.max_bytes = max_bytes
        self._ingestions = {}

    def ingest(self, manifest, content, *, extract_text=False):
        if not isinstance(content, (bytes, bytearray, memoryview)):
            raise EvidenceIngestionError("content must be bytes supplied by private storage")
        raw = bytes(content)
        if len(raw) > self.max_bytes:
            raise EvidenceIngestionError("evidence exceeds ingestion size limit")
        item = deepcopy(manifest)
        digest = hashlib.sha256(raw).hexdigest()
        if item.get("sha256") != digest:
            raise EvidenceIngestionError("uploaded bytes do not match manifest SHA-256")
        if item.get("byte_size") != len(raw):
            raise EvidenceIngestionError("uploaded byte size does not match manifest")
        item["status"] = "quarantined"
        item = validate_manifest(item, getattr(self.vault, "known_sources", None) or None)
        if item["evidence_id"] in self._ingestions:
            raise EvidenceIngestionError("evidence ingestion already exists")
        self.vault.register(item)

        try:
            scan = self.scanner.scan(raw)
        except Exception as exc:
            self._audit(item["evidence_id"], {"verdict":"error","error_type":type(exc).__name__})
            self._ingestions[item["evidence_id"]] = {"scan":"error","ocr":"not_started"}
            raise EvidenceIngestionError("malware scan failed; evidence remains quarantined") from exc
        if not isinstance(scan, dict) or scan.get("verdict") not in {"clean","infected","error"}:
            self._audit(item["evidence_id"], {"verdict":"invalid_attestation"})
            self._ingestions[item["evidence_id"]] = {"scan":"invalid","ocr":"not_started"}
            raise EvidenceIngestionError("scanner returned an invalid attestation")
        if scan.get("sha256") != digest:
            self._audit(item["evidence_id"], {"verdict":"digest_mismatch","scanner_engine":scan.get("engine")})
            self._ingestions[item["evidence_id"]] = {"scan":"digest_mismatch","ocr":"not_started"}
            raise EvidenceIngestionError("scanner attestation digest mismatch")
        if not isinstance(scan.get("engine"), str) or not scan["engine"].strip():
            raise EvidenceIngestionError("scanner engine identity is required")
        self._audit(item["evidence_id"], {"verdict":scan["verdict"],"sha256":digest,
                     "scanner_engine":scan["engine"]})
        result = {"evidence_id":item["evidence_id"],"sha256":digest,
                  "scan_verdict":scan["verdict"],"scanner_engine":scan["engine"],
                  "ocr_status":"not_requested","extraction_candidates":[]}
        if scan["verdict"] == "infected":
            self.vault.record_review(item["evidence_id"],"rejected","SYSTEM:SCANNER",
                                     "Malware scanner reported infected content.",
                                     self.clock().isoformat())
            result["ocr_status"] = "blocked_malware"
        elif scan["verdict"] == "error":
            result["ocr_status"] = "blocked_scan_error"
        else:
            self.vault.record_review(item["evidence_id"],"reviewed","SYSTEM:SCANNER",
                                     "Automated malware scan completed cleanly; human evidence review remains required.",
                                     self.clock().isoformat())
            if extract_text:
                if self.extractor is None:
                    result["ocr_status"] = "unavailable"
                else:
                    result["ocr_status"], result["extraction_candidates"] = self._extract(raw)
        self._ingestions[item["evidence_id"]] = deepcopy(result)
        return deepcopy(result)

    def _audit(self, evidence_id, metadata):
        recorder = getattr(self.vault, "record_event", None)
        if callable(recorder):
            recorder(evidence_id, "integrity_checked", "SYSTEM:SCANNER",
                     "Malware and file integrity scan.", self.clock().isoformat(), metadata)

    def _extract(self, raw):
        try:
            output = self.extractor.extract(raw)
        except Exception:
            return "failed", []
        if not isinstance(output, list):
            return "invalid_output", []
        candidates = []
        for entry in output[:500]:
            if not isinstance(entry, dict):
                continue
            text = entry.get("text")
            confidence = entry.get("confidence")
            page = entry.get("page")
            if not isinstance(text, str) or not text.strip() or len(text) > 20000:
                continue
            if not isinstance(confidence, (int,float)) or isinstance(confidence,bool) or not 0 <= confidence <= 1:
                continue
            if not isinstance(page,int) or isinstance(page,bool) or page < 1:
                continue
            candidates.append({"page":page,"text":text,"confidence":float(confidence),
                               "status":"unverified_candidate"})
        return "completed" if candidates else "no_candidates", candidates

    def get(self, evidence_id):
        result = self._ingestions.get(evidence_id)
        return deepcopy(result) if result else None
