# Anwani
## Verified Kenyan Geographical Data Infrastructure

Anwani is an independent geographical data infrastructure project
for building, verifying, maintaining and delivering authoritative,
structured geographical data about Kenya.

Its planned products and services include:

1. Kenya geographical reference database and versioned administrative geography.
2. Geocoding and reverse-geocoding services.
3. Place, address and geographical search with autocomplete and structured location resolution.
4. Spatial services, including point-in-area lookup, proximity search, distance calculations and boundary queries where authoritative data is available.
5. Location intelligence APIs for nearby places, facilities, markets and other indexed features.
6. Routing, travel-distance and estimated-travel-time services as a later capability, subject to suitable road-network data, licensing and validation.
7. Licensed geographical datasets, map-related services and enterprise geographical data services.

The project was previously developed under the internal name KenyaGeo.
Existing database identifiers and historical records may retain that
name during the transition.

## Mission

Provide reliable, traceable and machine-readable geographical data
for applications, institutions, businesses and developers.

Anwani treats geographical identity, administrative classification,
official codes, spatial boundaries and historical changes as distinct
data concerns that must be supported by evidence.

## Geographical classification systems

Kenya has distinct geographical and administrative classification
systems. Anwani models them separately rather than merging them into
one assumed hierarchy.

### Electoral
County → Constituency → Ward

### National Government Administration
County → Administrative Sub-county → Division
→ Location → Sub-location → Village

### County Government
County → County Sub-county → Ward → Village Unit

Relationships between classification systems must be explicitly
represented and supported by authoritative evidence.

### Village-first addressing

Anwani's Kenyan rural-addressing foundation is the **Kenya Village Registry**.
It will distinguish national-government administrative villages, county-government
village units, locally recognised settlements and census enumeration areas.
These are not interchangeable classifications. Every village/place identity
will have source-backed names, explicit administrative relationships, versioned
geometry where available and a permanent Anwani ID. Homesteads, buildings,
entrances and units will be separately addressable identities within this
geographic foundation.

The source extraction tool is documented in `docs/operations/village-source-ingestion-pipeline.md` and produces review-only staging candidates; it does not scrape or automatically verify records.

The national historical gazetteer source-record model is documented in
`docs/architecture/national-historical-gazetteer.md`. Its initial registry is
intentionally empty; it preserves source namespaces and provenance before any
permanent place identity or cross-system relationship is approved.

The acquisition and verification model is documented in
`docs/architecture/kenya-village-registry.md`. No national village coverage
is claimed until records have been acquired, reconciled and independently
validated county by county.

Official data acquisition templates for KNBS, the Ministry of Interior, county governments and county commissioners' offices are maintained in
`docs/operations/kenya-village-registry-data-acquisition-pack.md`. These are draft request templates; no requests have been sent and no dataset permissions are implied.

## Physical addressing and Chukua parcel delivery

Anwani's physical-address network is designed to work with Chukua's
independent parcel and logistics platform to support door-to-door delivery,
including rural last-mile delivery. Recipients should not need a P.O. Box,
postal code or Anwani app account merely to receive a parcel. Addresses,
postal designations, collection points and shipment destinations remain
separate concepts.

The shared product and API boundary is documented in
`docs/architecture/anwani-chukua-door-to-door-parcel-network.md`.
Posta and other postal operators may be optional integration partners; the
Anwani–Chukua service is not dependent on any one operator. Nationwide
coverage and regulated postal capabilities are future goals, not current
service claims.

## Versioned geographic dataset releases

Received geographic data is tracked through a governed, versioned release
registry. Each package retains its source namespace, release identity,
checksum, licence evidence, privacy assessment and review state. The registry
is intentionally empty until custodians provide datasets and the required
permissions are assessed.

The release lifecycle and publication gate are documented in
`docs/architecture/geographic-dataset-release-registry.md` and validated by
`scripts/validate_geographic_dataset_releases.py`. A package checksum is
not proof of authority, completeness or redistribution rights.

## GPS-aligned positioning and geospatial intelligence

Anwani is designed to complement GPS/GNSS, not replace satellite positioning.
Receivers estimate coordinates; Anwani turns those coordinates into useful
geographic context, durable place identities, physical addresses, entrance
references and, as validated road/path data becomes available, routing and
navigation services.

The forward geocoding domain service is implemented in
`scripts/forward_geocoding.py`; its source, privacy and ambiguity rules are
documented in `docs/architecture/forward-geocoding-service.md`.
The reverse geocoding domain service is implemented in
`scripts/reverse_geocoding.py`; its API, data and privacy boundaries are
documented in `docs/architecture/reverse-geocoding-service.md`.
The source-aware point-in-area resolver is implemented in
`scripts/point_in_area.py`; its scope and current data/API limitations are
recorded in `docs/architecture/point-in-area-resolution.md`.
The first geodesic measurement primitives are documented in
`docs/architecture/geospatial-measurement-primitives.md` and implemented in
`scripts/geospatial_measurement.py`; these are domain components, not yet a
public routing or nearby-search API.

The capability architecture is documented in
`docs/architecture/positioning-and-geospatial-intelligence.md`. The first
device-reported position observation validator is
`scripts/position_observation.py`, with its trust boundary documented in
`docs/architecture/position-observation-validation.md`. These foundations do
not yet constitute a live geocoding, mapping, routing or navigation service.

## Fast address registration and discovery

Anwani follows a **register first, verify progressively** model. A person may
create a provisional physical address using a device location, adjusted map
pin or manual description even when village or administrative details are
unknown. Administrative records, community evidence and official recognition
improve an address later; they are not universal registration prerequisites.

The domain design is documented in
`docs/architecture/address-discovery-and-progressive-registration.md`.
The current registration orchestration is documented in
`docs/architecture/address-registration-discovery-workflow.md`. It performs
bounded, consent-based nearby discovery before registration and presents
possible matches for user review. These are domain foundations, not yet a
deployed registration API or national address search service.

## Data quality and integrity principles

- Stable internal identifiers.
- Official names and codes where available.
- Evidence-backed geographical relationships.
- Source documentation and publication dates.
- Explicit verification status.
- Provenance and audit history.
- Historical and temporal version tracking.
- Spatial boundary integrity.
- No invented geographical records.
- No silent correction of conflicting source records.

Unverified or provisional records must never be represented as verified.

## Current reference data status

### Counties

The 47 constitutional counties are represented in constitutional
First Schedule order, with stable internal identifiers.

Their constitutional identities are marked verified against SRC-001.

### County codes

County-code mappings are maintained separately from constitutional
county identities.

The current mappings remain provisional pending individual
source-to-record verification.

### Source and evidence management

The project maintains a source register, evidence records and
documented exceptions.

The development API exposes a public `GET /v1/capabilities` discovery
endpoint. It reports the currently available county/source metadata
resources and explicitly lists geocoding, place search, verified boundaries
and routing as unavailable until their data and release gates are met.

A source being registered or its document being inspected does not
automatically verify every geographical record extracted from it.

## National IEBC Documentary Extraction — 2026

### Source

- Authority: Independent Electoral and Boundaries Commission (IEBC).
- Document: Kenya Gazette Notice No. 4491.
- Publication date: 27 March 2026.
- Registered source: SRC-007.
- Source verification: Document content verified.

### National extraction

- Counties: 47.
- Constituencies: 290.
- CAW code assignments: 1,450.
- Registration-centre records: 30,619.
- Record-bearing PDF pages: 234.

### Quality assurance

- Source PDF and text extraction checksums verified.
- National extraction validation passed.
- Independent CSV audit passed.
- National manifest provenance audit passed.
- Record identifiers are based on source PDF page and record position.
- Original published names and codes are preserved.

### Known exception: EXC-001

IEBC assigns CAW code `0493` to both GATITU/MURUGURU and
KAMAKWA/MUKARO in NYERI TOWN constituency.

The 12 affected records are preserved and linked to the open exception.

No automatic correction has been applied. Canonical identity remains
unresolved pending authoritative clarification.

### Limitations

This is documentary extraction data, not verified geographical
master data.

Registration centres are not villages or settlements.
CAW labels do not independently establish legal ward boundaries.
No boundary geometry or coordinates have been derived.

Master-data integration requires further verification and approval.

## Provenance and source licensing

Every source must be evaluated for authority, relevance, publication
date, completeness, verification status and applicable licence.

Source availability does not automatically grant redistribution
or commercial-use rights.

Datasets with restrictive or unclear licensing must remain subject
to publication and commercial-use review.

## Initial county reference API

A first read-only WSGI API is implemented in `scripts/anwani_api.py`.
It exposes `GET /healthz`, `GET /v1/counties`,
`GET /v1/counties/{countyId}`, `GET /v1/sources` and
`GET /v1/sources/{sourceId}`. County records and source metadata have separate
read scopes. Source endpoints return only an allowlisted metadata projection,
including verification and licensing status; they do not serve source files,
raw source URLs or private evidence. The API uses bearer authentication,
dataset-release metadata, HMAC-signed pagination cursors, bounded pagination,
request IDs, a process-local request limit (default 120 per minute) and
machine-readable errors. The service supports separate configured platform credentials through
`ANWANI_API_CLIENTS_JSON`, with client IDs, SHA-256 token digests, active
status and explicit geography scopes. Set `active` to `false` to disable a
client on the next service restart. The older single-token setting remains
available for local development. Credential issuance, rotation and revocation
workflows are not yet exposed; production must manage this configuration
through a protected secret/configuration service.

See `docs/operations/api-client-configuration.md` for the client configuration contract and operational limitations.

Run locally with:

```sh
ANWANI_API_TOKEN_SHA256="$(printf '%s' "$ANWANI_API_TOKEN" | sha256sum | cut -d' ' -f1)" \
  python scripts/anwani_api.py
```

Set `ANWANI_API_TOKEN` to a high-entropy secret in the deployment
environment; only its SHA-256 digest is configured in the service.
The built-in WSGI server is for local development only. Production
deployment requires a hardened WSGI server, TLS termination, secret
management, rate limiting, monitoring and operational controls.

The initial API deliberately exposes only the constitutional county
identity register. Provisional county-code mappings and documentary
IEBC extractions are not promoted as authoritative county identities.

## Commercial strategy

Anwani is being developed as an independent commercial data
infrastructure product.

Planned models include:

- Paid API access.
- Dataset licensing.
- Enterprise data services.
- Custom geographical data integration.

FarmDirect and FarmDirect Logistics are planned internal integration customers.
Logistics will consume approved geographic references and supported location
services through versioned APIs. Logistics retains responsibility for
transport routes, shipment execution, live tracking and delivery evidence.
Anwani remains independent and may serve other developers, platforms and
institutions.

## Public repository and data policy

This repository is intended to make the project's engineering,
architecture, standards, documentation and quality-assurance
approach transparent.

Repository visibility does not by itself grant permission to
redistribute third-party source documents or datasets.

Raw source documents, staged documentary extractions, credentials
and restricted commercial datasets are excluded from routine
public repository publication pending appropriate review.

No open-source licence is currently granted unless a licence
is explicitly added to this repository.

## Development policy

- Source datasets must be independently audited and validated.
- Verification status must be explicit.
- Conflicting source records must be preserved and documented.
- Master data must not be populated from assumptions.
- FarmDirect integration must use approved Anwani data.
- Anwani development must not modify existing FarmDirect files.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for the development plan.

## Project identity

Product: Anwani
Former internal project name: KenyaGeo
Domain: Kenyan geographical data infrastructure
Initial internal integration customer: FarmDirect


Bomet's source-backed five-group/25-ward staging extract is documented in `docs/operations/bomet-administrative-framework.md`; it does not contain village records or claim verified boundaries.

Bomet aggregate-count source observations, including the three per-sub-county breakdowns and unresolved source attribution, are maintained in `data/staging/bomet-administrative-framework.json`.

The Bomet source reconciliation now distinguishes the approved March 2023 CIDP from an earlier Assembly-hosted September 2022 version; see `docs/operations/bomet-administrative-framework.md`.

Bomet county sub-ward legislation and source uncertainty are assessed separately in `data/staging/bomet-subward-source-assessment.json`; sub-ward names are not yet promoted to village identities.

The 80 historical Bomet sub-ward name candidates are staged with full source provenance in `data/staging/bomet-subward-candidates-2021.json`; they are not verified village or boundary records.

Bomet's dated 2021, 2025 and 2026 sub-ward staffing schedules are recorded as separate source snapshots; they are not treated as authoritative boundary crosswalks.

The 2 April 2026 official Bomet vacancy schedule's 182 Sub-Ward Administrator Assistant III area rows are transcribed in `data/staging/bomet-subward-candidates-2026.json`. Blank source parent cells remain unresolved; the records are staffing-area references, not verified legal boundaries.

Bomet's 2025 recruitment evidence includes two separate official county-hosted schedule versions (177 and 180 positions); the discrepancy is retained as unresolved rather than interpreted as a change in legal geography.

The 2026 recruitment sequence is now recorded as 182 base posts in the 2 April advertisement plus four additional posts in the 8 April addendum (186 recruitment posts if additive). The advertisement explicitly supersedes the 2025 public recruitment advertisement; the 177-row 2025 Job Indent is retained as a separate planning source.

A dedicated validator now checks Bomet's 2021 (80), 2026 base (182) and 2026 addendum (4) staging snapshots, source-reference uniqueness, candidate IDs, and the rule that no permanent Anwani IDs or boundary geometries are invented. It runs in GitHub Actions before the unit-test suite.


## PostgreSQL-backed API runtime

The WSGI API can mount the durable canonical place registry and exact-version address resolver when configured with PostgreSQL:

```sh
python -m pip install -r requirements-api.txt
export ANWANI_DATABASE_URL='postgresql://...'
export ANWANI_DATABASE_SSLMODE='require'
export ANWANI_SERVICE_CLIENT_ID='chukua-service'
export ANWANI_SERVICE_API_TOKEN='<high-entropy-service-token>'
export ANWANI_SERVICE_SCOPES='geography:places:read,geography:addresses:read'
export ANWANI_DATASET_RELEASE='your-published-address-dataset-release'
# Only after migration 004 is approved, applied and verified:
export ANWANI_PLACE_CREATION_SCHEMA_READY='true'
export ANWANI_ADDRESS_SCHEMA_READY='true'
python scripts/anwani_api.py
```

The service token is hashed before it is placed in the API credential adapter. Keep the database URL and service token in the deployment secret manager. Public place lookup can use the existing canonical place tables in read-only mode. Place creation and address resolution remain disabled by default because their idempotency/address schema is still draft; enable the corresponding readiness flags only after migration 004 is approved, applied and verified. The API does not advertise an unbacked capability.
