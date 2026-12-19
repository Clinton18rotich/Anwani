# Provisional Address Capture Domain Service

**Status:** Domain validation and repository contract implemented; private discovery orchestration is implemented as a separate domain service. No HTTP endpoint or production database adapter is connected. Migration 002 remains DRAFT.

## Scope

`scripts/provisional_address_capture.py` validates a user-submitted physical-address capture and delegates atomic persistence to an injected repository. It supports device GPS, device network, manually placed pins and manual descriptions.

## Required controls

- Authenticated submitter reference.
- Explicit consent record independently checked for the `address_registration` purpose.
- WGS84 latitude/longitude and finite horizontal accuracy for coordinate-based methods.
- Timezone-aware capture timestamp for device and manual-pin captures.
- Manual descriptions cannot smuggle fabricated coordinates or device metadata.
- Entrance confirmation is a separate user assertion and requires a pin.
- Address IDs must match the Anwani opaque-ID format.
- The repository must atomically persist the address record and its creation event.

## Initial state

Device GPS/network captures receive `device_location_captured`, which means only that device-derived coordinates were submitted. Manual pin/description records remain `provisional`. All records are user-submitted and independently unverified. The response explicitly does not claim ownership verification or official postal recognition.

Residential, building, apartment and farm records default to private-residential privacy. Business and institutional records default to restricted-operational privacy; public visibility requires a separate reviewed policy.

## Security and privacy

The service does not return coordinates, landmark text or access instructions in its creation response. Exact coordinates and directions belong in protected storage with access controls and encryption. Do not place private coordinates in logs, QR payloads, public search indexes or analytics. Device location is captured only after an explicit foreground user action in the client.

## Duplicate detection and discovery

The separate `address_registration_workflow.py` coordinates the capture validator with the duplicate-candidate engine. It requires distinct `address_discovery` consent before spatial lookup, requests a bounded set of nearby records from an injected repository, returns privacy-minimised possible-match summaries, and requires explicit confirmation before creating a new address. Manual-description-only capture remains available without spatial discovery consent. The repository must use an indexed query and enforce caller-specific visibility; this domain layer does not scan the national register. Discovery remains advisory and does not automatically merge or block records.

## Repository contract

The injected repository implements `create_address_with_event(record, event_type, actor)` as one transaction. Production PostgreSQL/PostGIS adapter, API authentication, owner access, versioned edits, consent ledger, retention, encryption, QR issuance and real device permission UI are not part of this slice.

## Non-claims

A successful response creates a provisional Anwani address record only. It is not proof of residence, property ownership, parcel boundary, legal title, route reachability, official postal address or independent verification.
