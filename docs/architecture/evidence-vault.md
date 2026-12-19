# Anwani Evidence Vault

**Status:** Evidence metadata and policy foundation. This is not a deployed file store, upload API, malware scanner, identity service or public document repository.

## Purpose

Preserve the evidence trail behind place identities, village records, boundary observations and crosswalk decisions. Gazette notices, legal instruments, county registers, KNBS datasets, historical maps, boundary documents, community photographs and observations can be catalogued without turning their contents into public data.

## Immutable evidence identity

Each evidence object has an opaque evidence ID, source registry reference, source record reference, SHA-256 digest, media type, byte size, capture timestamp and evidence location (page, paragraph, row or other locator). The digest supports integrity verification after controlled retrieval. It does not prove who created a document or that the document is authentic.

A replacement or corrected scan receives a new evidence ID and may point to the prior record through `supersedes_evidence_id`. The earlier record is retained. A disputed or rejected item is never silently deleted.

## Privacy and licensing

Privacy class and licence status are separate. A public-looking document can still contain personal data; a public source is not automatically licensed for commercial republication. Redistribution is disabled unless the licence assessment permits it. Restricted, confidential and personal-data evidence cannot have a public URL.

The metadata validator checks source registration, digest shape, timestamps, source locations, licence constraints and supersession references. It does not inspect binary content, verify signatures, run malware scanning or decide copyright.

## Storage architecture

The metadata registry stores only a private `storage_ref`, never the binary. Production object storage must:
- use private buckets and encryption at rest and in transit;
- issue short-lived, purpose-bound access grants after authorisation;
- enforce role, source, case and evidence-level permissions;
- quarantine uploads pending file-type inspection and malware scanning;
- retain original bytes and compute SHA-256 at ingestion;
- preserve immutable versions and audit every read, export and download;
- apply retention schedules and lawful deletion/hold policies without rewriting the evidence history.

Do not store raw household coordinates, identity documents or private contact details in public metadata. Personal data must be minimised and separately protected.

## Review lifecycle

`submitted → quarantined → reviewed → accepted/disputed/rejected` is a workflow guide, not an automatic progression. Review status changes are append-only events. Acceptance for evidentiary use does not imply permission to republish.

## Current implementation

- `scripts/evidence_vault.py`: manifest validation, SHA-256 helper and in-memory test adapter.
- `data/schemas/evidence-manifest.schema.json`: manifest contract.
- `tests/test_evidence_vault.py`: validation, privacy, licensing, supersession and history tests.
- PostgreSQL persistence is drafted separately in migration 003; it has not been executed.

## Ingestion orchestration

`scripts/evidence_ingestion.py` adds an injected-adapter pipeline for content already supplied by trusted private storage. It verifies byte count and SHA-256, registers the item in quarantine, requires a scanner verdict with matching digest and engine identity, and blocks OCR unless the scan is clean. Malware detections are rejected; scan errors remain quarantined. OCR output is only an unverified candidate with page and confidence metadata.

The pipeline records scan attestations as audit events. PostgreSQL repository methods support the same audit and review operations. No scanner or OCR engine is bundled, and OCR text is not persisted by this foundation.

The evidence vault does not yet accept HTTP uploads or expose a public API.
