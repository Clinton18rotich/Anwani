# Digital Address Capture and Parcel Delivery Architecture

**Status:** Approved product direction; implementation is staged. Chukua is the selected working brand; legal, trademark and domain clearance remain outstanding.

## 1. Product direction

Anwani will provide digital physical addresses and address identity. Parcels will be delivered to those addresses through an independent logistics network, not by requiring customers to visit a physical post office.

The existing FarmDirect Logistics codebase is the starting transport engine, but the public service must be independently branded and usable by FarmDirect and unrelated businesses. Use **Chukua Logistics** as a working name only. Do not rename repositories, domains, legal entities, package identifiers or API namespaces until trademark, company-name and domain availability checks are complete and a migration plan is approved.

FarmDirect is one customer/integration, not the owner of the general parcel network.

## 2. Responsibility boundaries

- **Anwani:** permanent address/place identifiers, address records, capture provenance, verification lifecycle, address lookup and postal-address presentation.
- **Independent logistics network (working name: Chukua):** parcel bookings, quotes, provider selection, pickup, sorting/transfer, last-mile delivery, tracking, proof of delivery, returns and delivery exceptions.
- **FarmDirect:** an integration/customer that can request delivery for agricultural trades and other FarmDirect workflows.
- **Pesascrow:** escrow funding and release authority where a transaction uses escrow. Logistics charges and goods payments remain distinct. Logistics must not release escrow funds.
- **Postal operators/authorities:** official postal codes, P.O. Box services and regulated postal designations remain subject to the relevant authority or licensed partner. Anwani must not present its own digital address as an official postal address without authorisation.

## 3. Device-location capture before full geospatial services exist

Anwani clients should offer **Use my device location** during address creation. This is an explicit, user-initiated, foreground action using the device/browser location permission. It is not silent collection or continuous background tracking.

### Capture flow

1. Explain why location is requested: to create a provisional delivery address and help a courier find the correct entrance.
2. User taps **Use my device location**.
3. Request device permission and capture latitude, longitude, reported horizontal accuracy, capture timestamp and available capture method/provider metadata.
4. Display the pin on a map when available, plus a plain-language location summary where possible.
5. Ask the user to confirm that the pin marks the intended delivery entrance—not merely the centre of a parcel, farm or neighbourhood.
6. Allow manual pin adjustment and additional directions such as landmark, gate colour, building/unit, access hours and safe delivery notes.
7. Save the result as a **provisional, user-submitted location record** with a stable Anwani record ID. It is not yet a verified address, official postal address, proof of residence, property boundary or proof of access.
8. Allow the user to review, correct, replace or request deletion of the provisional record.

If permission is denied, unavailable, inaccurate or the device is not at the destination, allow a manually placed pin or landmark description. Never fabricate coordinates or silently substitute a county centroid.

### Minimum record and provenance

A provisional capture should retain, where available:

- stable provisional address-record ID;
- latitude and longitude in WGS 84;
- reported horizontal accuracy in metres;
- capture timestamp in UTC;
- capture method (device GPS, device network, manual pin, or manual description);
- submitter identity reference and consent event reference;
- intended feature (building, building entrance, unit, farm entrance, business, collection point, etc.);
- user-confirmed entrance flag;
- optional landmark/access instructions stored separately with stricter access controls;
- lifecycle status, schema version and audit timestamps.

Do not store device identifiers, advertising identifiers, continuous location history or unnecessary device telemetry. Keep exact coordinates and access instructions private by default. Encrypt them at rest and in transit, apply role- and purpose-based access, audit access, and disclose them only to authorised delivery participants when a parcel is booked.

A retention schedule must be defined before production rollout. The address owner must be able to update the pin and instructions; old versions should be retained only where there is a documented operational, dispute or legal need. Deletion and retention must respect applicable law and active parcel/dispute records.

## 4. Verification lifecycle

Use explicit states, not a single misleading verified boolean:

- PROVISIONAL — submitted by a user; not independently checked.
- DEVICE_LOCATION_CAPTURED — device supplied coordinates and accuracy metadata; still user-submitted.
- PHOTO_SUPPORTED — entrance/building photo supplied; image does not prove ownership or official status.
- COMMUNITY_CONFIRMED — corroborated by an approved community workflow.
- FIELD_VERIFIED — checked by an authorised field verifier under a recorded procedure.
- OFFICIALLY_RECOGNISED — supported by a named competent authority or authorised postal partner and evidence.
- DISPUTED, INACTIVE, SUPERSEDED — lifecycle states with reasons and audit history.

Verification must be scoped to what was actually checked. A GPS reading does not prove that a building exists, that the user owns or occupies it, that a parcel boundary is correct, or that a vehicle can reach the point. A photo does not establish legal ownership.

## 5. Digital address and parcel workflow

Each addressable feature receives an Anwani-owned stable identifier independent of any map vendor. A house, building entrance, apartment/unit, business, farm entrance, warehouse or collection point can have separate linked identities.

1. Recipient creates or selects an Anwani address and confirms the delivery entrance.
2. Sender creates a parcel booking with the independent logistics network, providing the Anwani address ID and only the delivery details needed for that shipment.
3. Logistics resolves the address through Anwani's versioned API and checks status, precision and freshness.
4. If the address is provisional or ambiguous, Logistics requests recipient confirmation or additional directions before dispatch; it must not silently treat the record as verified.
5. Logistics quotes the delivery charge and service level. The sender/payer accepts the charge before booking is confirmed.
6. Logistics manages pickup, sorting, handovers, last-mile delivery, tracking and proof of delivery.
7. Recipient receives tracking notifications and can update access instructions for that shipment without exposing them publicly.
8. Delivery completion is established by Logistics evidence and its defined recipient confirmation process, not by a map pin or Anwani geocoding result.

Anwani provides destination identity and location context; it does not operate couriers or claim a route is reachable unless a validated routing capability explicitly supports that claim.

## 6. Postal service positioning

The first release is a **digital physical-address and parcel-delivery service**, not a replacement for official P.O. Box or national postal-code systems.

Anwani may store and link official postal codes, P.O. Box references and postal operator identifiers only when sourced from an authorised/appropriately licensed source and clearly labelled with issuer and provenance. Official postal products, mailboxes, forwarding and regulated postal services require the relevant partnership or authorisation.

## 7. APIs and integration contract

Planned versioned capabilities:

- create a provisional address record;
- retrieve/update a record subject to owner/authorised-party access;
- search public or consented place records without disclosing private residences;
- resolve an address ID for a specific delivery purpose;
- return coordinate precision, verification status, provenance, dataset/schema version and freshness;
- create an expiring, shipment-scoped disclosure grant for Logistics;
- revoke or expire shipment access when no longer required.

Logistics must consume these APIs, not read Anwani's database. A stable address ID is not a bearer credential. API responses must minimise personal data and avoid exposing private coordinates to unauthorised callers.

## 8. Delivery-network independence and migration

The existing FarmDirect-Logistics repository is the technical starting point for the independent service. Keep the repository and existing API contracts stable during the transition. Introduce the independent public brand, tenant/customer model, documentation and deployment identity in a controlled migration. FarmDirect-specific concepts must remain adapters or integrations, not hard-coded assumptions in the transport core.

The network should support multiple customers, independent senders/recipients, businesses, collection points, multiple transport modes and third-party providers. No forced provider assignment, undisclosed fee or automatic acceptance of delivery completion.

## 9. Initial implementation sequence

1. Approve address-record identity, feature types, privacy classification and provisional status.
2. Review and test the provisional address capture schema and migration with append-only provenance/audit events. The current SQL remains a DRAFT and must not be deployed until PostgreSQL/PostGIS integration tests, access-control review, privacy review and migration approval are complete.
3. Add authenticated create/read/update APIs with explicit consent and field-level validation.
4. Add a lightweight client capture flow using foreground device geolocation and manual pin fallback.
5. Add shipment-scoped address disclosure between Anwani and the independent logistics service.
6. Add parcel booking and tracking integration.
7. Add verification workflows and approved field/community processes.
8. Add geocoding, place search and routing only after suitable data, licensing, validation and operational monitoring exist.


### 9.1 Address registry transaction and integrity contract

The draft registry migration enforces the following write contract:

- Create an address identity and its first version in one database transaction; the deferred current-version foreign key rejects an identity committed without version 1.
- Add later versions sequentially. The database locks the parent identity, rejects skipped/repeated version numbers and rejects feature-type changes, then advances the current-version pointer.
- Version and event history is append-only. UPDATE, DELETE and TRUNCATE are blocked for those history tables; permanent address identities cannot be deleted or truncated and must instead move through lifecycle states.
- Corrections create a new version and event. They must not rewrite the evidence originally submitted.

These constraints improve integrity but do not constitute a complete security boundary. Before production, the migration still requires PostgreSQL/PostGIS execution tests, role/grant design, row-level or equivalent tenant/owner access controls, encrypted coordinate/access-instruction handling, retention policy, and authenticated API-level consent/disclosure checks. The SQL is not approved for deployment merely because it is committed.

## 10. Non-negotiable safeguards

- No silent device-location collection or continuous tracking.
- No public exposure of a private home pin or gate instructions.
- No false claim that a provisional pin is a verified or official postal address.
- No use of centroids as exact delivery entrances.
- No guarantee of route distance, ETA or vehicle access until a supported routing service returns a validated estimate for the transport mode.
- No postal-code or P.O. Box invention.
- No parcel handoff to a courier without the required booking, fee acceptance and disclosure permissions.
