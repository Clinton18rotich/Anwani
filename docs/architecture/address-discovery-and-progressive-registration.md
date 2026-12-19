# Anwani Address Discovery and Progressive Registration

**Status:** Proposed implementation contract  
**Scope:** Kenya-first physical-address discovery and low-friction registration  
**Depends on:** Provisional Address Capture Service, Address Duplicate Detection, National Place Identity Model, Kenya Village Registry  
**Important:** This is a domain/API contract proposal. It does not mean address discovery, household registration, a production database, or a public registration API is currently deployed.

## 1. Product objective

A person must be able to obtain a usable Anwani physical-address identity quickly, even when the national administrative hierarchy is incomplete, a village is not yet in the registry, GPS accuracy is poor, or the person does not know formal administrative names.

The governing rule is:

**Register first; improve and verify progressively.**

Anwani must not require a person to find a chief, village elder, assistant chief, county office, KNBS record, P.O. Box or postal code before a provisional address can be created. Those sources may improve classification and confidence later; they are not universal registration gates.

## 2. Keep discovery separate from registration

The workflow has two distinct operations:

1. **Discover:** search for existing candidate places or addresses using the information the user is authorised to provide.
2. **Register:** create a new provisional address only after showing plausible existing matches and obtaining confirmation that the user is not selecting an existing record.

A failed search is not proof that a place does not exist. Search coverage and data freshness must be visible to the client.

## 3. Registration entry points

Support the same domain contract from multiple channels:

- Anwani mobile/web application.
- Chukua sender booking and recipient-confirmation flows.
- FarmDirect delivery and farm/business onboarding.
- Business, institution, property-manager and mapping-partner bulk onboarding.
- Assisted registration by an authorised field agent.
- Future USSD/SMS-assisted flows, where the interaction can obtain meaningful consent and safely confirm a location.

A recipient must not need an Anwani account or app to receive a parcel. A sender or authorised partner may initiate a provisional destination, but must not falsely claim that the recipient personally confirmed it. The record must distinguish creator, submitter, subject/occupant (if known), and confirmation actor.

## 4. Minimum viable capture

The first registration should ask only for what is necessary:

- Feature type: residence, building, entrance, apartment unit, farm, farm entrance, business, warehouse, institution, collection point or other.
- Capture method: device GPS, device network, manually adjusted pin or manual description.
- Coordinates and reported horizontal accuracy when a pin is supplied.
- Capture timestamp and coordinate reference system for device/manual-pin observations.
- Optional landmark or short description.
- Whether the user asserts that the pin identifies the actual entrance or an agreed handover point.
- Consent record and authenticated submitting principal.
- Optional known administrative context: county, sub-county, ward, location, sub-location and village. Unknown values remain unknown; clients must not force users to invent them.

Do not require a photograph, national ID, title deed, utility bill, elder's endorsement, postal address or exact household name for basic provisional registration. These may be optional evidence in specific later verification workflows, with purpose and privacy controls.

## 5. Capture quality and honest status

A GPS reading is evidence that a device reported a coordinate at a time; it is not proof of ownership, occupancy, building identity, entrance reachability or official recognition.

Use separate status dimensions rather than one misleading verified flag:

- **Lifecycle:** active, inactive, disputed, superseded.
- **Location capture:** description only, manually pinned, device location captured.
- **Evidence:** none, photo-supported, document-supported, field-observed.
- **Community review:** not reviewed, community-confirmed, community-disputed.
- **Independent verification:** not verified, independently verified, disputed.
- **Official recognition:** unknown, source-linked, officially recognised by a named authority/source.

Each status must retain who asserted it, when, under which method, against which source/evidence and within what scope. A community confirmation must not silently become official recognition. Device GPS must not automatically become independently verified.

Poor accuracy should lower confidence and prompt optional pin adjustment or later field review; it should not block the user from obtaining a provisional ID. Manual-description-only registration may create a provisional record without coordinates, clearly marked as not spatially resolved.

## 6. Discovery sequence

A client should progressively use the least intrusive signals available:

1. Search by Anwani ID or a previously shared address reference.
2. Search by human-readable name/alias and known administrative context, preserving source namespace.
3. If the user consents to location use, request nearby candidate addresses through a private, bounded spatial query.
4. Present only privacy-safe candidate summaries, such as approximate locality, feature class, verification level and a masked distance band.
5. Let the user select an existing address, report that it is theirs, or continue to create a new provisional address.

Do not reveal a private resident's name, phone, exact coordinates, access instructions or household details merely because another user is nearby. Do not use phone-number reverse lookup as a public discovery mechanism.

Search results must state the data release/freshness and whether the query covered administrative records, community places, user-created addresses or only a subset. No results means “no match found in available data,” not “no address exists.”

## 7. Duplicate and related-feature review

Before creating a new address, run a candidate duplicate check where a spatially resolved record and a relevant private index are available.

- Same feature class and nearby coordinate: possible duplicate, send for review.
- Building and building entrance, farm and farm entrance, or residence and building: possible related features, not duplicates by default.
- Missing accuracy or incomplete source coverage: cautious review.
- Same name, same village, or same coordinate alone must never trigger an automatic merge.
- A user may proceed when no clear match exists; the system may flag the record for later review rather than impose an indefinite registration block.

Duplicate detection must be bounded, rate-limited and backed by a spatial index in production. A full all-pairs scan over the national address register is not an acceptable request-path implementation. Candidate generation must not disclose coordinates or private address text to the client.

Only an authorised review workflow may confirm duplicate identity, and the decision must preserve both source records, evidence, history and an auditable relationship. Do not delete the losing record or silently redirect existing shipment references.

## 8. Permanent identity and progressive improvement

Issue an opaque permanent Anwani ID after the registration transaction is accepted. The ID identifies the place record, not its current name, coordinates, owner, occupant or postal designation.

Later improvements append versioned observations and evidence:
- user adjusts pin or landmark;
- occupant claims an existing address;
- recipient confirms an entrance for a shipment;
- field agent records an observation;
- community reviewer submits a scoped confirmation;
- county or national source provides an administrative relationship;
- authorised authority recognises an address or place.

Corrections must preserve prior versions and provenance. A new entrance, apartment unit, farm entrance or collection point may be a separate related identity rather than an edit to the parent building/place. Do not change a permanent ID because a name changes or a boundary is adjusted.

## 9. Claiming and delegated registration

An address may be created before its occupant has an Anwani account. Claiming must be a separate, verified association process.

- Do not infer that the creator owns or occupies the place.
- A parcel sender may nominate a recipient but cannot claim the address for them.
- Recipient confirmation must be bound to a challenge delivered through an appropriate verified channel or an authorised assisted process.
- A successful claim establishes a verified relationship to the account under a stated claim method; it does not establish legal property ownership.
- Disputed claims remain visible to authorised reviewers and must not disclose private details to competing claimants.
- Support shared premises, family members, tenants, landlords, caretakers and business operators with distinct relationship types and revocable permissions.

## 10. Chukua delivery integration

For a parcel, Chukua may request a shipment-scoped destination confirmation. Anwani returns only the details authorised for that shipment and recipient-confirmed purpose.

The delivery destination is a snapshot/reference bound to the exact address version and entrance/handover choice confirmed for that shipment. A later address correction must not silently redirect an in-flight parcel.

Anwani does not promise that a courier can reach a pin. Chukua determines coverage, route, service tier, safety, operational reachability and proof of delivery. If the entrance is unknown, Chukua can request a recipient-confirmed pin or landmark, with its provenance and verification status clearly retained.

The recipient need not install Anwani. Notification and confirmation can use an available channel through the relevant platform; MaxCom may later deliver messages, but does not own address or shipment truth.

## 11. Privacy and security requirements

- Private residential and farm coordinates are private by default.
- Exact coordinates and access instructions are not returned in public search, public QR pages, analytics or unauthenticated APIs.
- Address creation consent is not consent to disclose the address to delivery providers.
- Each disclosure is purpose-bound, client-bound, shipment/service-bound, time-limited and revocable where operationally possible.
- Record every access grant, disclosure, revocation and privileged read in an audit trail.
- Use encryption at rest for private location and access data, separate key management, least-privilege service identities and bounded retention.
- Rate-limit discovery and protect against coordinate enumeration, scraping, stalking and address harvesting.
- Do not make a nearby result identifiable by returning a highly precise distance or unique private feature description.
- Separate public business listings from private household address records.

## 12. Reliability and abuse controls

- Registration writes must be idempotent so a mobile retry cannot create multiple identities.
- Validate payload size, coordinate ranges, accuracy, timestamps, feature types and consent.
- Apply per-principal and per-client rate limits and abuse monitoring.
- A failed duplicate service must be explicit; it must not be treated as a confirmed no-match.
- Temporary administrative-data outages must not prevent provisional capture.
- Persist the original capture and provenance; do not silently replace a stale coordinate with a geocoded estimate.
- Keep manual description and assisted registration available when device location permission is denied.
- A user can refuse optional location access and still register a text-described provisional place.

## 13. Implementation sequence and release gates

1. **Domain contract:** align provisional capture, duplicate review, claim and discovery result models.
2. **Repository and migration review:** review and test the currently draft provisional-address migration; enforce append-only history, row-level access policy, grants, transactional ID/version creation and audit.
3. **Private discovery index:** spatially index only authorised records; implement bounded candidate queries and privacy-safe summaries.
4. **Authenticated API:** expose scoped discovery, create, claim and update operations with idempotency and rate limits.
5. **Client capture UX:** device permission, accuracy display, map pin adjustment, landmark, optional administrative context and manual fallback.
6. **Chukua integration:** shipment-scoped destination confirmation and time-limited disclosure, only after the security contract and encrypted snapshot storage are implemented.
7. **Pilot:** begin with a small, measurable service area; test urban, peri-urban and rural capture, low-connectivity operation, duplicate handling and recipient confirmation.
8. **Scale:** onboard businesses, institutions, property managers, delivery partners, counties and authorised mapping programmes; expand coverage based on data quality and operating capacity.

Do not promote the draft migration, claim national coverage, advertise official postal codes, or expose private address lookup until the corresponding release gates have passed.

## 14. Success measures

Measure:
- median time from starting capture to receiving a provisional ID;
- share of registrations completed without staff assistance;
- share of records with usable entrance/handover location;
- reported GPS accuracy distribution;
- duplicate candidate rate and confirmed duplicate rate;
- false-positive duplicate review rate;
- successful recipient confirmation rate;
- percentage of Chukua deliveries reaching the agreed destination on first attempt;
- privacy incidents, unauthorised lookups and revoked disclosures;
- coverage by county and rural/urban setting, with unknown areas clearly reported.

The primary success criterion is not the number of IDs issued. It is whether a sender and a delivery provider can reliably identify and reach the correct agreed physical destination without requiring every resident to navigate a lengthy administrative registration process.
