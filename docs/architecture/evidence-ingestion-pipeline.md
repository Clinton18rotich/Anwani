# Evidence Ingestion and Verification Pipeline

**Status:** Orchestration foundation with injected scanner/OCR interfaces. No production upload endpoint, object store, malware engine, OCR engine or live identity integration is included.

## Controlled ingestion

1. A trusted private-storage adapter stages bytes in a non-public quarantine area.
2. The ingestion service checks byte size, byte count and SHA-256 against the submitted manifest.
3. Metadata is registered with initial status `quarantined`.
4. An injected malware scanner returns a verdict, engine identity and digest attestation.
5. Infected files are rejected. Scanner errors or mismatched attestations leave the item quarantined.
6. OCR is permitted only after a clean scan.
7. Extracted text is returned as an unverified candidate with page number and confidence. It is never promoted into a place record, crosswalk or authoritative source automatically.

## Trust boundaries

The scanner must independently inspect the staged bytes and attest to the same digest. A caller-supplied claim that a file is clean is not sufficient. The OCR engine is an extraction aid, not an authority. Low-confidence or malformed extraction output is discarded. Human reviewers must compare extracted content against the original evidence.

## Privacy

OCR output may contain personal data. Production deployments must restrict access, redact or minimise unnecessary personal data, define retention periods and avoid indexing confidential content into public search. OCR candidates should be stored in a separately protected workspace if persistence is added.

## Failure handling

- Digest or byte-size mismatch: reject before registration.
- Scanner error or invalid attestation: preserve quarantine state.
- Malware verdict: mark rejected and never run OCR.
- OCR failure: preserve clean scan/review status; do not invent text.
- Duplicate evidence ID: reject idempotently at the repository boundary.

## Deployment work still required

Private object storage, streaming upload, MIME sniffing, file signature checks, archive-bomb limits, malware scanner integration, OCR provider integration, reviewer authentication, access grants, retention/legal-hold policy, real PostgreSQL integration tests and operational monitoring remain separate milestones.
