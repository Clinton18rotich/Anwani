# Address Registration Discovery Workflow

**Status:** Domain orchestration implemented; production repository, API and client are not connected. Persistence is blocked pending the [canonical permanent-address identity model](permanent-address-identity-and-versioning.md).

## Purpose

The `scripts/address_registration_workflow.py` module coordinates the provisional capture validator and duplicate-candidate generator. It provides one domain path for previewing possible existing addresses before creating a new provisional address.

## Flow

1. Authenticate the submitting principal.
2. Validate the capture payload.
3. Independently confirm consent for the distinct `address_discovery` purpose.
4. For coordinate-based captures, call the repository's bounded nearby-address lookup.
5. Compare the submitted location with authorised nearby records using the conservative duplicate-candidate engine.
6. Return privacy-minimised possible-match summaries without coordinates, accuracy or landmark text.
7. Return the possible matches to the client and require an explicit `confirm_new_address` decision before creating a new provisional record. Without confirmation, the workflow returns `confirmation_required` plus the safe preview and creates nothing.
8. Reconfirm `address_registration` consent in the capture service before persistence.

Manual-description-only registration remains available. It is reported as not spatially resolved and does not trigger a spatial lookup.

## Repository contract

The repository must implement `find_nearby_addresses(principal_ref, latitude, longitude, radius_m, limit)`.

It must:
- use a spatial index rather than scan the national register;
- enforce principal/client permissions before returning candidate records;
- exclude private records the caller is not permitted to discover;
- enforce the supplied radius and limit in the database query;
- return only address ID, feature type, coordinates and horizontal accuracy for internal comparison;
- never return exact private data to the API caller through this method.

The workflow caps one lookup at 250 records. The existing pairwise comparison engine is therefore bounded to a manageable request size. The repository must fail closed if it cannot enforce the privacy policy.

## Permanent identity gate

A duplicate candidate is not an identity match and must never trigger an automatic merge. The final repository must allocate one permanent ID atomically, make creation idempotent, preserve version history and enforce privacy in the database. The current separate address and place draft registries must be reconciled before production persistence.

## Important limitations

- Discovery is advisory and coverage is explicitly incomplete. No match is not proof that no address exists.
- Possible matches do not automatically block registration or merge records.
- The user must explicitly acknowledge creation of a new address after reviewing possible matches.
- The preview is not a reservation, lock or duplicate-free guarantee. The current capture repository contract only promises atomic record-plus-event persistence. Request idempotency, durable preview/audit linkage and concurrent-registration safeguards remain production release requirements.
- The current domain service does not yet provide an authenticated HTTP endpoint, PostgreSQL/PostGIS adapter, signed preview token, durable discovery audit, claim flow, or encrypted private-location storage.
- The current provisional-address migration remains DRAFT and must not be applied.

## Consent separation

`address_discovery` and `address_registration` are distinct purposes. Consent for creating an address does not automatically authorise searching for nearby private addresses. Manual-description-only capture performs no spatial discovery and therefore requires only registration consent.

## Tests

`tests/test_address_registration_workflow.py` covers consent separation, bounded repository calls, privacy-minimised output, manual-description fallback, explicit confirmation, possible matches, malformed repository records and result limits.
