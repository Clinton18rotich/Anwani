# PostgreSQL Crosswalk Decision Persistence

**Status:** Draft migration and DB-API repository adapter. Not deployed; migration 003 remains explicitly DRAFT.

## Storage

The draft migration adds `kg_place.crosswalk_decision_events`, retaining the source-scoped relationship, reviewer reference and role, decision/status, explanation, evidence references, valid-time interval, recorded timestamp, authority basis and supersession reference.

The table is append-only: UPDATE, DELETE and TRUNCATE are rejected. Decision IDs are unique. A trigger obtains a transaction-scoped advisory lock per relationship before checking recorded-time ordering, so concurrent inserts for one relationship cannot bypass the monotonic-time rule. Evidence JSON must contain source ID, source record reference and a precise evidence location.

## Repository

`scripts/crosswalk_decision_repository_postgres.py` uses parameterised DB-API statements and caller-managed connection configuration. It supports append and bounded ordered history reads. The repository expects a decision already validated by the domain ledger.

## Security and authority boundaries

- The database does not authenticate the reviewer or prove delegated authority.
- The application must verify the reviewer principal against a separately governed identity/authority registry before insertion.
- Source IDs and evidence shape are checked in SQL, but source registry membership, document authenticity, legal commencement and licence permissions require application/source-catalogue checks.
- Evidence documents are not stored in this table; use separately protected object storage with integrity hashes and access auditing.
- Do not expose reviewer principal references or restricted evidence through public APIs.

## Verification gap

Repository tests use a fake DB-API connection. They prove parameterisation, transaction-context rollback behaviour and bounded history query construction, not PostgreSQL trigger correctness or concurrency. Before migration approval, add isolated PostgreSQL/PostGIS integration tests covering concurrent inserts, append-only triggers, FK behaviour, evidence constraints, ordering and transaction rollback. Obtain independent security/privacy review. No migration has been executed.
