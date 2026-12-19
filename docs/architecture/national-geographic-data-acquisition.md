# National Geographic Data Acquisition Engine

**Status:** Intake and validation foundation only. Four acquisition workstreams are recorded as planned; no external requests have been sent, no packages have been received and no source data has been imported.

## Purpose

Coordinate lawful acquisition of administrative geography, village gazetteers, census village references, enumeration-area metadata, boundaries, historical maps and official crosswalks. Keep each source in its own namespace until a separately reviewed reconciliation decision exists.

## Acquisition lifecycle

`planned → submitted → response_received → permission_review → ready_for_ingestion`

Requests may also be placed on hold, declined or closed. A ready request requires a recorded custodian response, release reference and licence assessment. If the licence requires permission, the written permission reference must be recorded before readiness.

## Package intake

Every received package must have:
- A registered source and acquisition request.
- Custodian release reference and source record-set description.
- SHA-256 digest, byte size and media type.
- Private storage reference and receipt timestamp.
- Separate privacy and licence assessments.

The integrity verifier checks the actual bytes against the recorded digest and size. It does not parse or publish the package.

## Privacy exclusions

The acquisition workflow explicitly excludes household names, national identity numbers, personal phone numbers, household questionnaires, identifiable household coordinates, personal village-elder records and payment details. A package manifest that declares these classes is rejected.

## No implied permission

A publicly viewable webpage, research citation, or a KNBS catalogue entry is not automatically permission to redistribute an underlying dataset. Licence and custodian release must be assessed separately. Reference-only material can support research and provenance but cannot be republished as a dataset.

## Next ingestion gates

After package integrity and rights review, source-specific parsers should produce quarantined source observations. Gazette notices, national administrative registers, county village-unit registers, KNBS village references and census enumeration areas must retain distinct classifications. Existing Gazette CSV ingestion and national gazetteer validators remain the next-stage tools; no crosswalk or permanent Anwani identity is created automatically.


## Initial national workstreams

The planning ledger currently records four unsent workstreams:
1. Ministry of Interior — national administrative village registers and Gazette changes.
2. KNBS — privacy-screened 2009/2019 village references, EA metadata, boundaries and crosswalks.
3. County governments — county village-unit registers and enabling legal instruments.
4. Bomet County — pilot county register, source definitions and legal instruments.

These are planning records, not requests or approvals. The ledger validator prevents the repository from claiming requests were sent or packages received unless the recorded state is updated with the required evidence.
