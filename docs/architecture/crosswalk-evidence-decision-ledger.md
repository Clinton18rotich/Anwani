# Administrative Crosswalk Evidence and Decision Ledger

**Status:** Domain validation and in-memory append-only test adapter only. No production persistence or reviewer authentication.

## Purpose

Every cross-system relationship decision must be traceable to source evidence, an authorised reviewer role, an explanation and two separate clocks: when the relationship was valid and when Anwani recorded the decision.

## Decision event

The event stores a stable decision ID, relationship ID, source-scoped record references, relationship type, decision, resulting status, private reviewer reference, reviewer role, reason, precise evidence locations, valid-time interval and timezone-aware recorded timestamp. Evidence references may include document version and SHA-256 digest. Raw documents and personal data are not embedded in the decision.

## Status and authority

Candidate and corroborated relationships are not authoritative confirmation. An `authoritatively_confirmed` event requires a `confirm` decision, the competent-authority representative role and a documented authority basis. Application role labels are not proof of real-world authority; production identity and delegation checks must be supplied by an independently governed reviewer registry.

## Append-only behaviour

The domain adapter rejects duplicate decision IDs and backwards recorded timestamps, returns defensive copies and never edits an earlier event. Corrections must be new events that dispute, supersede or replace an earlier decision while preserving the audit trail.

## Limits

The current adapter is in-memory and will lose events on process exit. It is not a database ledger, cryptographic audit log or production workflow. It does not verify source document authenticity, licence, legal commencement, reviewer identity or authority. It does not promote relationships into the Bomet crosswalk or assign permanent Anwani IDs.

## Production acceptance gates

Before deployment, implement a PostgreSQL append-only table with transaction-safe uniqueness and ordering, database permissions preventing UPDATE/DELETE/TRUNCATE, authenticated reviewer identities, role/delegation verification, evidence object storage with integrity hashes, access audit, dispute/appeal workflow, concurrency tests and independent privacy/security review. Authority confirmation must be tied to the relevant legal instrument and competent custodian, not merely a user-selected role.