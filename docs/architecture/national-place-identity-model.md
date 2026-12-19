# National Place Identity Model

**Status:** Foundational architecture specification  
**Scope:** Kenya first; designed for later African expansion  
**Owner:** Anwani  
**Related specifications:** Shared spatial data model, historical place identity, Kenya Village Registry and digital address capture.

## 1. Purpose

Anwani needs one consistent identity system for places people, public services, businesses and delivery networks refer to. It must work from a nationally recognised administrative area down to a particular building entrance, while preserving the difference between a place, administrative unit, physical feature, address and parcel.

This is a common identity layer. It does not claim every place is already mapped, verified, publicly searchable or legally recognised.

## 2. Core rule: identity is not geometry or a name

Every Anwani place receives an opaque, permanent internal identifier. Names, coordinates, boundaries, postal references, map-provider IDs and administrative codes are attributes or external references; none is the primary key.

Identity must survive spelling and language changes, aliases, administrative reclassification, boundary revisions and map-provider changes. A new building, replacement building, subdivision or merged site must not automatically inherit an old identity. Record the evidence and relationship, then decide whether it is the same place, successor, component or distinct place.

No identity match may be made solely because records share a name or approximate coordinates.

## 3. Place classes

The registry supports extensible, namespaced classifications.

### 3.1 Administrative and community geography
- Country and county.
- National administrative sub-county, division, location, sub-location.
- Constituency and electoral ward.
- County-government sub-county, ward and village unit.
- National administrative village.
- Locally recognised village or settlement.
- Neighbourhood, estate and locality.
- Census enumeration area as a separate statistical geography.

These classifications are distinct. A census enumeration area is not automatically a village. An electoral ward is not interchangeable with a national administrative location. County-government village units are not automatically identical to nationally administered villages.

### 3.2 Land, rural and agricultural places
- Land parcel reference (identity only; no title claim).
- Farm or agricultural holding; homestead or compound.
- Field, production plot and grazing area.
- Apiary, fishpond, aquaculture site, greenhouse, nursery and orchard.
- Farm gate, farm entrance, livestock loading point.
- Water point and agricultural facility.

A farm may contain multiple parcels and operational sites. A parcel may host multiple activities over time. Anwani identifies geographical places; FarmDirect or another authorised client owns operational, tenancy, ownership and production records.

### 3.3 Built environment and premises
- Building, building entrance and service entrance.
- Apartment, floor, room or separately addressable unit.
- House or dwelling.
- Business premises, warehouse, shop, factory and industrial site.
- School, hospital, clinic, government office and public facility.
- Worship, cultural and community facility.
- Market, stall, shop unit and collection point.
- Transport terminal, station, stop and depot.

A building and its entrances are related but distinct identities. A unit may be addressable without being publicly discoverable. A business identity is not the same as the premises it occupies.

### 3.4 Transport and access features
- Road, street, path, track and named route segment.
- Bridge, crossing, footpath and access corridor.
- Gate, driveway, loading bay and delivery entrance.
- Pickup/drop-off point, parcel locker or collection point.
- Landing site, jetty and other access point.

A road is not a delivery entrance. A route segment does not prove that a particular vehicle can reach a property. Chukua owns operational route execution, driver telemetry and delivery evidence.

### 3.5 Indoor and vertical places
- Campus or site; building; block or wing; floor.
- Unit, room, suite, counter or service desk.
- Indoor pickup point.

Indoor hierarchies may be incomplete. A unit can be referenced even when its parent floor or block has not yet been mapped.

## 4. Identity and relationship model

A place record contains a permanent Anwani place ID, controlled classifications, lifecycle status, names and aliases with language/source/validity, optional containing-place relationships, optional spatial-feature references, source/evidence references, verification scope/status, valid-time and record-time metadata, and privacy/discoverability classification.

Relationships are typed and time-aware. Initial relationship types:
- part_of — component of a larger place;
- located_within — spatial containment, without implying legal or administrative authority;
- administered_by — administrative responsibility;
- member_of — membership in a named classification;
- entrance_to — entrance serving a building, compound or site;
- accesses — physical access connection;
- occupies — business or organisation uses premises;
- successor_to / predecessor_of — historical identity transition;
- near — approximate proximity only, never containment;
- serves — facility or access point serves a place.

Every relationship has a source, confidence/verification status, effective dates and recorded dates. Do not infer parentage from a point falling inside a polygon unless the operation is explicitly a spatial containment result and labelled as such.

## 5. Separate the address from the place

A place can have multiple addresses, and an address can contain multiple delivery instructions or aliases. Distinguish:
1. Place identity: what real-world place is being referred to.
2. Address representation: a human-readable way to identify or describe it.
3. Spatial feature: point, line or polygon representing its location or extent.
4. Entrance/access point: specific approach or arrival point.
5. Postal designation: official postal code, P.O. Box or delivery designation issued by an authorised body.
6. Client business record: e.g. FarmDirect farm, Chukua shipment, school registry or property-management unit.

Anwani-generated digital addresses must not be represented as official postal addresses unless issued or authorised by the relevant postal authority or licensed partner.

## 6. Multiple geometry and precision

A place may have no geometry yet, a provisional user pin, one or more entrance points, a mapped footprint, a parcel or administrative polygon, or several access paths/entrances.

Geometry is independently versioned and carries coordinate reference system, capture method, source, capture/valid time, positional accuracy, verification scope and licence. A GPS point is not a parcel boundary. A building footprint is not proof of ownership. A polygon centroid is not a delivery entrance.

Do not manufacture precise coordinates from a village name, postal label, map tile or administrative centroid. If the entrance is unknown, retain the place identity and mark access unresolved. Allow the recipient to confirm a pin or landmark as provisional.

## 7. Privacy and disclosure

Classify records and fields separately:
- public reference geography;
- public facility/business listing;
- private residential place;
- sensitive operational site;
- confidential access instructions;
- restricted geometry or evidence.

Exact homestead coordinates, household locations, private farm entrances, photographs and access instructions are private by default. Public place search must not expose them. Access is purpose-bound, least-privilege, time-limited and audited.

A stable place ID is not authorisation to read private details. Chukua receives only the minimum destination and entrance information needed for an authorised shipment, under a shipment-scoped disclosure grant. Consent to create an address is not blanket consent for future disclosure.

## 8. Verification is scoped, not binary

Supported states may include UNASSESSED, USER_SUBMITTED, DEVICE_CAPTURED, PHOTO_SUPPORTED, COMMUNITY_CORROBORATED, FIELD_CHECKED, AUTHORITY_CONFIRMED, DISPUTED, INACTIVE and SUPERSEDED.

The record must state what was checked, by whom or which process, under what authority, against which evidence and when. A field visit may verify that an entrance exists without verifying ownership, postal status, boundaries or legal address recognition.

## 9. Historical identity

Names, classifications, relationships and geometries are bitemporal/versioned. Preserve when a fact was valid in the real world and when Anwani learned or recorded it.

Rename, split, merge, abolition, transfer and reclassification events follow the historical place identity specification. Historical lookup must not silently redirect a shipment or user to a successor. Current destination and reachability require confirmation.

## 10. External identifiers and interoperability

Store external identifiers in a namespaced reference table with issuer, identifier, source, licence, validity and matching status. Examples may include government administrative codes, KNBS references, county register IDs, postal references, OpenStreetMap IDs and map-provider IDs.

External identifiers are not Anwani IDs. Do not scrape or bulk-copy restricted datasets. Respect source licences, attribution and redistribution conditions. A match remains a candidate until reviewed under documented rules.

## 11. Search and API behaviour

Planned versioned API capabilities:
- search by name, alias, classification, administrative context or authorised external ID;
- retrieve a place by permanent ID;
- list parent/child or typed relationships;
- resolve a place as at a historical date;
- retrieve geometry only where permitted;
- request delivery-purpose resolution with precision and verification metadata;
- create and revoke purpose-bound disclosure grants.

Search results must disclose ambiguity rather than select an arbitrary same-name village, estate or business. Responses include API version, dataset release, source provenance, freshness and verification scope. Private records require authenticated, authorised access; public search uses privacy-filtered projections.

## 12. Data quality and lifecycle

Ingestion is staged:
1. Preserve immutable source snapshot and checksum.
2. Record source licence, custodian, date and coverage.
3. Parse source records without inventing missing fields.
4. Normalise names while preserving original spelling.
5. Generate candidate matches and duplicate warnings.
6. Review identity, classification, parentage and geometry separately.
7. Record reviewer, evidence and decision.
8. Publish a versioned release with a changelog.

No automatic merge or deletion on name similarity. Disputed, rejected and superseded candidates remain auditable. Dataset coverage must be reported by geography and place class; a populated county list must never imply village or address coverage.

## 13. Ownership boundaries

- Anwani owns place/address identity, geographic reference data, provenance, verification and disclosure APIs.
- Chukua owns transport bookings, provider assignment, routing execution, live tracking, custody and proof of delivery.
- FarmDirect owns farm, trade, production and agricultural operational records, referencing Anwani IDs where useful.
- Pesascrow owns escrow and financial records; location records do not authorise payment release.
- MaxCom delivers communications on behalf of each platform; it does not create authoritative place, shipment or payment status.

## 14. Delivery sequence

1. Adopt this identity vocabulary and JSON contract.
2. Add database entities and append-only relationship/history migrations only after schema, privacy and migration review.
3. Implement authenticated place create/read/update and alias/relationship APIs.
4. Implement provisional device capture and entrance confirmation.
5. Implement privacy-filtered search and shipment-scoped disclosure.
6. Integrate verified administrative and village datasets as licences and authoritative sources permit.
7. Add building/entrance/unit capture, QR plaque lifecycle and indoor addressing.
8. Add geocoding, reverse geocoding and routing only when validated datasets and engines are available.

This specification does not mean those runtime capabilities are already implemented.
