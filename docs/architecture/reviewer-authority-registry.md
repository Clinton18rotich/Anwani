# Reviewer Authority Registry

**Status:** In-memory policy adapter, event schema and draft PostgreSQL persistence. No identity verification, issuer authentication, durable deployment or live reviewer accounts.

## Separation of concerns

Anwani distinguishes the authenticated person from the authority granted to that person. Authentication answers who signed in; a grant answers which review actions that principal may perform, for which sources and during which period. A grant does not itself prove that its issuer is legally competent.

## Roles and permitted actions

- Community reviewer: submit evidence and local observations; cannot corroborate or confirm authoritative administrative relationships.
- Geography reviewer: corroborate, dispute and request more evidence.
- Senior geography reviewer: those actions plus reject or supersede review outcomes.
- Competent-authority representative: may confirm an authoritative relationship only when the grant contains a mandate reference and basis.

Source-scoped grants apply only to listed source IDs. An empty source list means no source restriction, not permission to exercise legal authority beyond the grant's mandate. Production policy should normally issue narrow scopes.

## Decision binding

`authorise_decision()` checks the reviewer grant against both source records in a crosswalk decision. It evaluates the grant as known at the decision's recorded timestamp, preventing a later grant from retroactively legitimising an earlier decision. The role stored on the decision must match the active grant.

## Valid time and recorded time

Grants have a valid-from/optional valid-to interval and a timezone-aware recorded timestamp. Revocations are separate append-only events. The in-memory query supports a recorded-as-of view so historical review authority can be reconstructed. Revocation prevents later authorisation but does not invalidate decisions lawfully recorded before the revocation became effective; retrospective invalidation requires a separate governed decision process.

## PostgreSQL draft persistence

Migration 003 adds `kg_place.reviewer_authority_events` for immutable grant and revocation events. Database triggers enforce append-only behaviour, per-principal recorded-time ordering, source-reference shape, same-principal revocation and single revocation of a grant. A competent-authority grant must carry a mandate reference and basis.

The repository adapter provides parameterised inserts and bounded history queries. The migration remains DRAFT and has not been executed. Fake DB-API tests do not prove PostgreSQL trigger correctness or concurrency.

## Required production controls

1. Authenticate the principal with a strong identity provider and bind a stable private principal reference.
2. Authenticate the grant issuer and verify its organisational role and delegation.
3. Verify any competent-authority mandate against the actual legal instrument and custodian.
4. Enforce least-privilege source scopes, expiry, revocation and periodic recertification.
5. Require separation of duties for high-impact decisions and log all access.
6. Protect personal reviewer data and never expose private principal references in public APIs.
7. Add real PostgreSQL integration tests for concurrent grant/revocation writes, constraints, permissions and rollback.

The current adapter is an engineering foundation. Do not create real reviewer accounts or treat these grants as legally effective.
