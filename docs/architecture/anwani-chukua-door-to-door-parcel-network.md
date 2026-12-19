# Anwani–Chukua Physical Address and Door-to-Door Parcel Network

**Status:** Approved — binding cross-platform architecture baseline  
**Scope:** Kenya-first; future regional expansion  
**Owners:** Anwani (addressing) and Chukua (postal/parcel transport)  
**Decision principle:** Build an independent physical-address and parcel-delivery network. Do not make Posta or any single postal operator a prerequisite.

## 1. The product idea

The long-term customer experience is simple: a sender gives a recipient's Anwani address, Chukua transports the item through its network, and the parcel is delivered to the recipient's agreed physical destination—ideally their door or a confirmed safe handover point.

The purpose is to reduce the need for recipients to travel to distant collection offices or wait for parcels to reach a town-level pickup point before they can collect them. Door-to-door service is the target experience, including rural last-mile delivery.

Anwani and Chukua work together as two independent platforms with a clean API contract. They may be presented to customers as one connected postal and parcel service, without merging their ownership, databases, accounts, security boundaries or commercial responsibilities.

This document records the intended architecture. It does not claim that either platform currently offers a live postal service, nationwide door-to-door coverage, or all required regulatory authorisations.

## 2. Clear platform responsibilities

### Anwani owns the destination identity

- Permanent digital identities for places, buildings, premises, units, entrances and collection points.
- Human-readable address descriptions and structured geographic relationships.
- Geocoding and geographic resolution when those capabilities are implemented and supported by reliable data.
- Address capture, user confirmation, provenance, verification status and version history.
- Purpose-bound disclosure of private destination details to an authorised delivery for a specific shipment.
- Optional association of an address with a postal designation or preferred collection point, where supplied by an authorised source or the user.

Anwani does not book vehicles, dispatch couriers, run parcel hubs, track drivers or declare delivery complete.

### Chukua owns the parcel service

- Sender and recipient service journeys, parcel acceptance and shipment booking.
- Service availability, rates, service levels, collection and delivery options.
- Sorting, hubs, line-haul, route legs, local delivery partners and dispatch.
- Driver/agent assignment, operational tracking, custody events and delivery attempts.
- Recipient contact for the specific shipment, proof of delivery, exceptions, returns and claims.
- Parcel handling, service billing and delivery customer support.

Chukua does not create or silently alter Anwani's authoritative place identities, nor does it independently publish private address data.

## 3. Four concepts must remain separate

1. **Physical address:** where a place, building, unit or entrance actually is.
2. **Postal designation:** a postal code, P.O. Box or other designation issued by an authorised postal authority or provider.
3. **Collection point:** a post office, parcel shop, locker, agent, hub or other place where a recipient elects to collect an item.
4. **Shipment delivery destination:** the exact destination and handover point agreed for one shipment.

A recipient may have a physical Anwani address without a P.O. Box or postal code. A recipient may also choose a collection point for one parcel and door delivery for another. None of these records should be conflated.

Anwani-issued IDs are digital physical-address references; they must not be represented as officially assigned postal codes or postal designations.

## 4. Customer experience

### Sender

1. Selects door-to-door, collection-point or another supported service.
2. Enters or scans the recipient's Anwani ID, or creates a provisional destination if one does not yet exist.
3. Confirms the recipient and delivery instructions through an authorised flow.
4. Sees the service option, price, coverage and delivery estimate before paying.
5. Hands over the parcel at an available collection point or requests sender pickup.
6. Receives tracking and meaningful status updates.

### Recipient

1. Receives a shipment notification through an available channel.
2. Confirms or corrects the delivery destination for that shipment, subject to sender and service rules.
3. Chooses an available delivery option: door delivery, agreed safe handover point, or collection point.
4. Receives an arrival/attempt notification and can coordinate a suitable handover.
5. Confirms receipt or raises an issue through the shipment's dispute process.

A recipient does not need to install Anwani or manually register an address before receiving a parcel. A sender, business, property manager, delivery partner or authorised mapping programme may already have created the destination. If not, Chukua's flow can offer a quick, consent-based provisional address capture through Anwani.

## 5. Address resolution and last-mile truth

- Anwani returns only the address information that the caller is authorised to receive for the declared purpose.
- The customer confirms the actual delivery entrance or handover point. A village centroid, building centroid, map pin or postal code is not proof that a courier can reach the door.
- If the exact entrance is unknown, the shipment may use a recipient-confirmed pin, landmark and instructions marked with their provenance and verification status.
- Chukua determines operational reachability, service coverage, suitable transport mode, route, ETA and delivery attempt outcomes.
- Anwani does not promise a route or ETA unless it has a validated capability explicitly advertised by its API. Chukua remains authoritative for operational route execution and ETA.
- If door delivery is unavailable or unsafe, Chukua must disclose the available alternative before booking or obtain the recipient's agreement to a changed handover point. It must not silently downgrade door delivery to distant collection.
- A failed geocode or temporary Anwani outage must not erase or corrupt an existing shipment. Chukua may use a securely retained, consented shipment snapshot with provenance and freshness metadata.

## 6. Coverage model

Door-to-door should be the intended service, but availability must be honest and granular.

Chukua may offer:
- door-to-door delivery;
- sender pickup and door delivery;
- door-to-door collection and delivery;
- delivery to a recipient-selected parcel point;
- rural last-mile handover through a locally suitable provider;
- scheduled or route-based delivery where immediate service is unavailable.

Coverage is determined by Chukua's verified operating network, not by the mere existence of an Anwani address. A valid address does not guarantee that every vehicle or service tier can reach it.

Show coverage and service promises at the address/service-area level. Do not claim national coverage until it has been measured and operationally demonstrated.

## 7. Privacy and consent

- A permanent Anwani ID is not permission to reveal private coordinates, resident identity, phone number or access instructions.
- Address creation consent is not blanket consent to disclose the address to every courier.
- For each shipment, Chukua requests the minimum destination details under a shipment-scoped, purpose-limited authorisation.
- Exact residential/farm coordinates and access instructions remain private by default, encrypted at rest and excluded from public search, QR payloads and analytics.
- Revoke or expire access when the shipment purpose ends, subject to lawful evidence-retention requirements.
- Driver access is limited to assigned shipments and the time needed to complete or resolve the delivery.
- Proof-of-delivery data is stored by Chukua and does not automatically become public Anwani address evidence.

## 8. Postal and regulatory independence

The product may provide a postal-like parcel and delivery service through Chukua's network, but it must not claim to be a licensed postal operator or offer regulated services before the relevant legal, licensing and operational requirements have been assessed and satisfied.

Posta and other postal operators may be potential interoperability or service partners, but none is a technical or commercial dependency. Where a customer has a P.O. Box or official postal designation, Anwani may link it as an external reference with source and authority metadata. The physical address and Chukua delivery journey remain independently usable.

## 9. Commercial model

Anwani and Chukua maintain separate pricing, contracts, accounts and revenue records.

- Anwani may charge for enterprise address APIs, bulk premises onboarding, verified business listings, address management and approved data services.
- Chukua may charge for parcel acceptance, pickup, line-haul, sorting, last-mile delivery, optional insurance and returns.
- Any bundled customer price must be transparently apportioned between the two services.
- No address registration fee should be required merely to make a recipient deliverable. Basic recipient address capture should be low-friction; any paid verification or premium data service must be clearly optional.

## 10. Reliability and event contract

- Chukua creates and owns the shipment ID and shipment lifecycle.
- Anwani owns address IDs, address versions and disclosure grants.
- Chukua stores the exact address version/reference and consented shipment destination snapshot used for a booking, with provenance and timestamp.
- Address corrections after booking must not silently redirect an active shipment. The sender/recipient must confirm a destination change and Chukua must record it as a shipment event.
- Shipment status events are authored by Chukua and delivered to Anwani only where needed for an authorised address-holder experience; Anwani must not reinterpret them as address verification.
- Use idempotent API calls, versioned contracts, bounded retries, durable event delivery and reconciliation. Either platform must continue to operate through the other's outage, with clearly marked stale or unavailable enrichment.


## 10A. Binding Anwani–Chukua address and operational-location contract

The following ownership boundary is mandatory:

- **Anwani is authoritative** for permanent geographic/place/address identities, stable IDs, address/entrance identity where registered, version history, geographic relationships, source provenance and verification status.
- **Chukua is authoritative** for shipment-specific pickup/drop-off selection, customer-confirmed operational entrance or safe handover point, route/dispatch execution, driver GPS/telemetry, custody and proof of delivery.
- Chukua must never create a second permanent address registry, assign its own competing Anwani identity, or write shipment telemetry/delivery evidence back as authoritative address truth.
- A shipment's Anwani address ID and address version are immutable historical references. A later Anwani correction creates a newer address version; it must not rewrite an existing shipment or redirect it.
- A sender/recipient may confirm a different entrance or handover point for one shipment. That is an operational override for that shipment only, recorded with actor, consent, time and provenance; it does not mutate Anwani's permanent address.
- A Chukua shipment binding must preserve the Anwani API version, dataset release, source/provenance references, verification state and retrieval timestamp. No version, source, coordinate or verification claim may be invented when the current API cannot supply it.
- Exact coordinates, recipient contact details, gate codes and access instructions are not part of the public address binding. Where needed, Chukua stores a separate encrypted shipment-scoped operational snapshot, retaining the source address ID/version, source release/API version, provenance, retrieval/capture timestamps and consent/disclosure reference.
- The snapshot is a protected cache/evidence copy for one shipment, not a new address identity. It must be disclosed only to an authorised participant for the relevant purpose and time window, and must expire/revoke under the applicable retention and lawful-evidence rules.
- An Anwani ID does not grant access to private location data. Address registration consent is not blanket courier-disclosure consent.
- A temporary Anwani outage must not corrupt an existing shipment. Chukua may continue from a previously authorised, encrypted snapshot and must mark the enrichment's freshness accurately.
- Centroids, administrative boundaries and approximate GPS observations are not proof of a reachable delivery entrance. Chukua must obtain customer confirmation and independently determine operational reachability.

### Current API limitation and implementation gate

Anwani's current development API exposes county reference and public source metadata only. It does not yet expose permanent address/place resolution, versioned address retrieval or shipment-scoped private disclosure. Therefore this contract defines the required future integration; it does not claim that the endpoints are live. Chukua must treat manually supplied/customer-confirmed locations as operational inputs with explicit provenance, never fabricate an Anwani ID, address version or official verification state.

The companion API contract is `docs/architecture/chukua-address-disclosure-api-contract-v1.md`. Chukua's shipment-side binding contract is `docs/architecture/anwani-shipment-destination-contract.md`, with its non-secret payload schema at `docs/contracts/shipment-destination-binding-v1.schema.json`. Both repositories must evolve these contracts together through reviewed, versioned changes.

## 11. Rollout sequence

1. Keep the current fast, provisional address registration path; do not block registration on village verification.
2. Complete a secure Anwani address repository and authenticated address/disclosure APIs.
3. Complete Chukua's independent shipment and custody lifecycle.
4. Integrate address resolution and shipment-scoped disclosure.
5. Pilot a limited door-to-door service area with measured pickup, first-attempt, successful-delivery, exception and cost metrics.
6. Add more counties and service partners only when coverage, safety, support and unit economics are demonstrated.
7. Add business bulk onboarding, recipient claim flows, collection-point networks and postal-operator interoperability as optional channels.

## 12. Explicit non-goals

- No dependency on Posta, a P.O. Box or a postal code to create an Anwani physical address.
- No assumption that every parcel must go to a post office or central collection station.
- No claim that all addresses are currently routable or door-accessible.
- No automatic exposure of private residential locations.
- No automatic address merge based only on proximity or matching names.
- No assumption that the existence of an Anwani ID means Chukua serves that destination.
- No live nationwide postal-service or regulatory-authorisation claim.
