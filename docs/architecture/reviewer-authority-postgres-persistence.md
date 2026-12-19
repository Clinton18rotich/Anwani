# PostgreSQL Reviewer Authority Persistence

**Status:** Draft migration and repository adapter only. Migration 003 remains DRAFT.

## Event model

`kg_place.reviewer_authority_events` stores immutable grant and revocation events. A grant records the private principal reference, role, issuer, basis, optional source scope, valid-time interval, recorded timestamp and (for competent-authority representatives) mandate reference and basis. A revocation references the original grant and records who revoked it, why and when.

Database triggers enforce append-only behaviour, per-principal recorded-time ordering, source-reference shape, same-principal revocation and single revocation of a grant. Advisory transaction locking serialises concurrent writes for a principal.

## Repository adapter

`scripts/reviewer_authority_repository_postgres.py` provides parameterised grant/revocation inserts and bounded ordered event history. Authentication and grant validation remain the responsibility of the application service.

## Security boundary

The database does not prove that a principal is a real person, that an issuer represents an organisation, or that a mandate is legally valid. Those checks require trusted identity, organisational and legal-instrument registries. A reviewer must never self-assign a role. Public APIs must not reveal private principal references or confidential grant evidence.

## Verification

Fake DB-API tests cover parameterisation and query construction only. Before migration approval, run real PostgreSQL integration tests for trigger ordering under concurrent writes, revocation FK and same-principal checks, append-only permissions, role constraints and rollback. Migration 003 has not been executed.
