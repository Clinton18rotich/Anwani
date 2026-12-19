# Anwani — Development Roadmap

## Vision

Build an independent, authoritative and commercially sustainable
geographical data infrastructure for Kenya.

Anwani will provide verified geographical reference data, spatial
information, APIs and licensed datasets to developers, institutions,
businesses and platforms.

## Phase 1 — Identity and project foundations

- [x] Establish independent geographical data project.
- [x] Define Anwani as the public product identity.
- [x] Establish repository documentation.
- [x] Define geographical data integrity principles.
- [x] Separate electoral, national-government and county-government
      classification systems.
- [ ] Establish final repository publication and licensing policy.

## Phase 2 — Source registry and provenance

- [x] Establish source registry.
- [x] Record source identifiers and publication information.
- [x] Define evidence and verification requirements.
- [x] Establish documented data exceptions.
- [ ] Complete source-by-source licensing and redistribution review.
- [ ] Expand source coverage and verification.

## Phase 3 — Geographical classification model

- [x] Define distinct geographical classification systems.
- [x] Establish administrative-unit relationships.
- [x] Define cross-system relationship requirements.
- [x] Establish stable internal identifiers.
- [ ] Complete and validate the geographical classification model.
- [ ] Expand historical and temporal relationship coverage.

## Phase 4 — County reference data and codes

- [x] Establish the 47 constitutional county records.
- [x] Preserve constitutional county ordering.
- [x] Establish stable county identifiers.
- [x] Separate county identity from external code namespaces.
- [x] Record county-code mappings with provisional status.
- [ ] Independently verify every county-code mapping.
- [ ] Establish formal reference-data release criteria.

## Phase 5 — Documentary extraction and validation

- [x] Register the 2026 IEBC Gazette source.
- [x] Extract national electoral registration-centre records.
- [x] Record extraction provenance and checksums.
- [x] Complete national extraction validation.
- [x] Document EXC-001 without silently correcting source records.
- [ ] Resolve open exceptions through authoritative evidence.
- [ ] Expand extraction coverage to other administrative sources.
- [ ] Approve eligible records for master-data integration.

## Phase 6 — Database integrity and migration infrastructure

- [x] Establish PostgreSQL and PostGIS foundation.
- [x] Establish database schemas for reference, spatial,
      provenance, registry and audit data.
- [x] Establish canonical initial migration.
- [x] Implement migration execution and tracking infrastructure.
- [x] Implement geographical membership evidence protections.
- [x] Implement spatial integrity protections in the schema.
- [ ] Complete migration and database integrity test coverage.
- [ ] Validate the complete migration against a clean database.
- [ ] Establish repeatable backup and recovery procedures.

## Phase 7 — Spatial and boundary data

- [x] Establish spatial feature and versioning foundations.
- [ ] Identify authoritative boundary sources.
- [ ] Review spatial data licensing and redistribution rights.
- [ ] Acquire and validate approved boundary datasets.
- [ ] Implement geometry quality and topology validation.
- [ ] Establish boundary version history.
- [ ] Link approved spatial features to geographical identities.

## Phase 7A — Kenya Village Registry

- [x] Define village-first rural addressing direction and separate village classifications.
- [x] Define the national-government, county-government, locally recognised and census-EA distinctions.
- [x] Define source acquisition, governance, privacy, licensing and verification requirements.
- [x] Define permanent village/place identity, names, memberships, relationships and geometry provenance.
- [ ] Build a national source inventory and county-by-county acquisition tracker.
- [x] Prepare formal draft data-request templates for KNBS, the Ministry of Interior, county governments and county commissioners' offices.
- [x] Register official Ministry of Interior village-elder programme and National Treasury geographic-classification references, without claiming access to personal registers or boundary datasets.
- [ ] Acquire and review Ministry of Interior administrative-unit Gazette notices and current registers.
- [ ] Request permitted KNBS 2019 cartographic village references and metadata; exclude confidential household data.
- [x] Add Parliamentary evidence reproducing KNBS's village/EA mapping explanation and register the March 2026 SCOA classification reference; request the primary KNBS crosswalk before any equivalence is encoded.
- [ ] Acquire county village-unit legislation, schedules, registers and available boundaries for all 47 counties.
- [ ] Extract and validate village records with source-page/notice provenance and effective dates.
- [x] Build a review-only Gazette/register CSV ingestion pipeline with stable source-row candidate IDs, explicit classification, duplicate/conflict flags and parent-relationship exceptions.
- [x] Add automated tests for no inferred records, no name-based merges, source provenance and no automatic verification.
- [x] Register three official Bomet source references and record conflicting published counts (1,275 / 1,977 / 2,027 villages; 66 / 72 / 77 locations; 177 / 182 / 190 sub-locations) as unresolved source discrepancies, not verified totals.
- [x] Create a Bomet pilot source profile and written clarification questions; no village records have been fabricated or loaded.
- [x] Capture Bomet's five published county group headings and 25 ward names in a separate source-backed staging framework; keep legal hierarchy and IEBC boundary validation open.
- [x] Cross-check Bomet ward names against the FY 2025/2026 Annual Development Plan and Spatial Plan; preserve spelling/name-order variants as unresolved source observations.
- [x] Extract per-sub-county location, sub-location and village aggregate counts from the 2020/21 and 2023/24 Bomet ADPs; preserve office attribution and reconcile totals only as source observations.
- [x] Distinguish the approved March 2023 Bomet CIDP (1,275 county-reported villages) from an earlier Assembly-hosted September 2022 CIDP version (2,027); preserve version status and attribution rather than treating the latter as the approved plan.
- [x] Register Bomet's 2014 coordination Act, 2019 amendment Bill/committee report and 2021 sub-ward recruitment references; document legal-status uncertainty and prohibit treating sub-wards as villages or sub-locations without operative evidence.
- [ ] Pilot reconciliation and local verification in Bomet County.
- [ ] Build a versioned national village gazetteer and read-only API after source and licensing gates.
- [ ] Expand and publish county-by-county coverage with explicit gaps and quality metrics.

**Exit criteria:** A published release contains only reviewed records with explicit classification, provenance, verification dimensions, parent relationships, geometry quality and reuse permissions. No inferred village names, confidential census household data or unsupported national completeness claims.

## Phase 8 — Data quality and release management

- [x] Establish source provenance requirements.
- [x] Establish explicit verification statuses.
- [x] Establish documented exception handling.
- [x] Add automated county and county-code integrity/provenance validation with regression tests and CI (`scripts/validate_county_data.py`).
- [ ] Expand automated data-quality reporting to additional classifications and spatial datasets.
- [ ] Establish independent validation and review procedures.
- [ ] Define dataset versioning and release conventions.
- [ ] Establish reproducible data publication workflows.

## Phase 9 — Anwani API and location services

- [x] Define the initial versioned HTTP API contract and public response/error envelopes (`docs/api/http-api-contract-v1.md`).
- [x] Expose public API capability discovery so clients can distinguish implemented endpoints from planned services.
- [ ] Implement and validate service-level objectives.
- [x] Implement authenticated, versioned county reference lookup endpoints with provenance and bounded pagination (`scripts/anwani_api.py`).
- [x] Implement separately scoped, read-only public source metadata list and detail endpoints with signed pagination, licensing/verification fields and an allowlisted response that excludes raw source URLs, documents and private evidence.
- [x] Harden the initial county API with HMAC-signed release-bound cursors, request IDs, strict query parsing and a bounded process-local request limit.
- [x] Add separate environment-configured platform credentials with unique client IDs, token digests, geography scopes and active/inactive controls. Automated issuance/rotation, secret-manager integration and distributed rate limiting remain pending.
- [ ] Expand geographical and administrative-unit lookup endpoints after source verification.
- [ ] Implement geocoding: resolve a structured or free-text address/place description into a location, with confidence and provenance.
- [ ] Implement reverse geocoding: resolve coordinates into candidate place and administrative descriptions, without overstating precision.
- [ ] Implement place search, suggestions and autocomplete.
- [ ] Implement administrative hierarchy and cross-classification queries.
- [ ] Implement point-in-area resolution and spatial boundary queries where verified geometry is available.
- [ ] Implement privacy-aware proximity search and distance calculations.
- [ ] Establish a searchable place/facility index with source, freshness and verification metadata.
- [ ] Evaluate routing, road-network distance and travel-time estimates as a later service, using appropriately licensed and validated network data.
- [ ] Implement API authentication, scoped access, rate limits and abuse protection.
- [ ] Implement usage metering, subscription management and fair-use controls.
- [ ] Publish API documentation, SDK/examples and service status information.

**Exit criteria:** Core lookup, geocoding, reverse-geocoding, search and spatial services are validated, documented and securely consumable by independent clients. Routing remains a separately gated capability until its data quality and licensing are established.

## Phase 10 — Address identity, HouseScan and digital parcel addressing

- [ ] Define stable Anwani identities for buildings, entrances, units, farms, businesses and collection points.
- [ ] Define provisional user-submitted address records and explicit provenance/verification lifecycle.
- [ ] Implement foreground device-location capture with permission, accuracy, timestamp and manual-pin fallback.
- [ ] Implement private address storage, owner controls, correction/deletion workflows and audit access.
- [ ] Implement shipment-scoped address disclosure to authorised delivery providers.
- [ ] Design HouseScan photo/GPS support without treating photos or GPS as proof of ownership or official address.
- [ ] Design QR address plaques and privacy-safe public scan pages.
- [ ] Integrate parcel booking, delivery, tracking and proof of delivery with an independent logistics network.
- [ ] Link official postal codes and P.O. Box references only from authorised sources.
- [ ] Establish postal operator and regulatory partnership requirements.

**Exit criteria:** A user can create and manage a provisional digital delivery address, explicitly capture or manually place its entrance, and authorise a logistics provider to use it for a specific shipment without making unsupported claims of official postal recognition or verification.

## Phase 11 — Commercialisation and licensing

- [ ] Establish dataset-specific licensing policies.
- [ ] Define commercial API access plans.
- [ ] Define dataset licensing models.
- [ ] Establish enterprise service offerings.
- [ ] Establish customer support and service-level policies.
- [ ] Review applicable legal and regulatory requirements.

## Phase 12 — FarmDirect and independent logistics integration

FarmDirect and FarmDirect Logistics are planned internal customers.
Logistics is the transport operator and consumes Anwani geographic references
and location services through versioned APIs.

- [ ] Define versioned integration contracts for FarmDirect and Logistics.
- [ ] Map location requirements to stable Anwani identifiers.
- [ ] Provide approved county and administrative reference data.
- [ ] Integrate geocoding, reverse-geocoding, place search and spatial lookup when implemented.
- [ ] Support Logistics pickup and destination resolution without treating geocoding as customer consent or proof of road access.
- [ ] Define provenance, confidence, version, freshness and outage/fallback behaviour.
- [ ] Establish data update and version synchronization procedures.
- [ ] Keep both clients independent of Anwani's internal database schema.
- [ ] Preserve privacy boundaries for exact farm, homestead and recipient coordinates.

No unverified geographical records should be introduced into
FarmDirect through this integration.

## Phase 13 — External developers and enterprise adoption

- [ ] Publish developer onboarding documentation.
- [ ] Provide API keys and customer access management.
- [ ] Establish developer support.
- [ ] Onboard external platform integrations.
- [ ] Establish enterprise data delivery workflows.
- [ ] Monitor data quality, availability and commercial performance.

---

## Release principle

A phase is not complete merely because its design or initial
implementation exists.

Completion requires appropriate implementation, validation,
documentation and evidence.

Verified geographical data must remain distinguishable from
provisional, documentary, staged and unresolved records.
- [x] Transcribe all 80 named sub-ward references from the Bomet Public Service Board's October 2021 two-page appendix, preserving source spelling, page provenance and unresolved parent/legal status; add count and page-break regression tests.
- [x] Compare Bomet 2021, 2025 and 2026 sub-ward recruitment schedules; preserve each as a dated operational snapshot and avoid assuming sub-ward/sub-location legal boundary equivalence.
- [x] Transcribe the 182 numbered rows in Bomet's official 2 April 2026 sub-ward staffing schedule, retaining source page provenance and unresolved parent cells; add regression tests.
- [x] Record the conflicting official Bomet 2025 sub-ward recruitment schedule versions (177 and 180 positions) without choosing a definitive boundary count.
- [x] Capture the 8 April 2026 official addendum's four additional Sub-Ward Administrator Assistant III areas as a separate snapshot; verify the 2 April advertisement's explicit supersession of the 2025 public recruitment advertisement.
- [x] Add a CI validator for Bomet's 2021/2026 base/addendum source snapshots, unique source IDs, exact counts and no-invented-boundary safeguards.
