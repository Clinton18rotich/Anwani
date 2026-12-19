# Kenya Village Registry — Architecture and Acquisition Plan

**Status:** Approved product direction; data acquisition and implementation are staged.  
**Product:** Anwani  
**Initial geographic scope:** Kenya, all 47 counties  
**Registry principle:** Village-level place identity is the starting point for Kenyan rural addressing. It is not a claim that every legal or administrative system uses one identical village hierarchy.

## 1. Purpose

Build an independently maintained, evidence-backed national village and settlement gazetteer that can support digital addressing, geocoding, local search, public services, agriculture, emergency response and parcel delivery.

Anwani must begin with real Kenyan village identities and their administrative context. It must not generate village names from map labels, infer villages from census enumeration areas, or treat a Google Maps result as authoritative.

A village record is a geographic identity. A homestead, building, entrance, business or unit inside that village is a separate addressable feature with its own stable Anwani identity.

## 2. Important distinction: village is not one universal administrative level

The product may use village as its smallest practical starting unit for rural addressing, but the registry must preserve the different legal and operational meanings of village:

1. **National-government administrative village:** a village associated with the national administration structure, including location and sub-location records maintained by the Ministry of Interior and evidenced by applicable administrative-unit records and Gazette notices.
2. **County-government village unit:** a devolved unit established by a county under Part VI of the County Governments Act. Sections 48 and 52–53 provide for county village units, village administrators and village councils. The number and boundaries of these units depend on county legislation.
3. **Locally recognised village/settlement:** a place recognised by residents and local leadership. It may be known locally without being a separately gazetted national administrative unit or county village unit.
4. **Census enumeration area (EA):** a statistical collection area. It is not automatically a village and must never be relabelled as one without independent evidence.

These are separate classifications. They may overlap geographically, share names or have different boundaries. Anwani must store explicit relationships and evidence rather than merge them by name.

## 3. Governance and local verification

Anwani's field model should work with the relevant offices and community knowledge:

- National administration: county commissioners' offices, deputy county commissioners, chiefs, assistant chiefs and village elders, as applicable to the area.
- County government: county departments responsible for devolution/administration, county and ward administrators, village administrators and village councils where established under county law.
- KNBS: census cartographic and statistical source records, subject to confidentiality and reuse restrictions.
- Residents and local institutions: community confirmation of commonly used names, landmarks, settlement extents and corrections.

A chief, assistant chief, village elder, village administrator or village council may provide evidence within their role. Anwani must record who confirmed what, the authority/role claimed, the date, evidence and review outcome. A community confirmation does not itself amend a Gazette notice, county law or official boundary.

Personal names, phone numbers, identity documents and other contact details of local verifiers are private operational data. They must not appear in public village API responses or public source datasets. Public records should expose only an appropriate verification method/status and, where authorised, the institution/office rather than personal contact details.

## 4. Source acquisition strategy

### 4.1 Priority sources

| Priority | Source / custodian | Target records | Use and limitation |
|---|---|---|---|
| P0 | Ministry of Interior and National Administration | Current and historical national administrative units; counties, administrative sub-counties, divisions, locations, sub-locations and villages; Gazette notices and amendments | Primary source for national-government administrative classification. Preserve each notice and effective date. |
| P0 | KNBS 2016–2019 census cartographic mapping programme | Sub-location and enumeration-area maps; village boundary identification; mapping metadata and available generalised village/settlement records | Critical discovery and cross-check source. Request permitted village-level outputs and metadata. Enumeration areas are not villages. |
| P0 | County governments and County Assemblies | County village-unit legislation, schedules, maps, CIDPs, official village registers, village administrator/council records and local settlement information | Primary source for county-government village units and county-held local records. Obtain county-by-county. |
| P1 | County commissioners / national administration county and sub-county offices | Administrative unit registers, local names, village lists, leadership verification channels and changes | Local validation and source discovery. Obtain written confirmation and source provenance. |
| P1 | IEBC and other relevant boundary authorities | Constituency and electoral ward reference records and boundary evidence | Separate electoral classification; use for cross-reference, not to infer village membership without spatial evidence. |
| P1 | National mapping / land / survey authorities | Authoritative topographic, cadastral or administrative boundary data where publication and reuse are permitted | Spatial reference and boundary corroboration; licensing and authority must be assessed per dataset. |
| P2 | Community institutions and residents | Local names, aliases, landmarks, settlement descriptions, boundary disagreements and missing villages | Community evidence; must be attributed and independently reviewed before authoritative status. |

### 4.2 2019 census use

The KNBS census cartographic mapping programme used mobile devices and GPS to identify homesteads, households and other features, and generated sub-location and enumeration-area maps. KNBS has also described working with chiefs, assistant chiefs and village elders to identify village boundaries during the preparatory mapping exercise.

Anwani should request the following from KNBS through an appropriate formal data-access process:

- National inventory of sub-locations and enumeration areas used for the 2019 census.
- Available village-name registers or village boundary references created during cartographic mapping.
- Public/releasable generalised village boundary products, if they exist.
- Metadata, coordinate reference systems, capture dates, source methods and known limitations.
- Written terms covering access, storage, derived works, redistribution and commercial use.
- A clear statement of which census materials are restricted or confidential.

**Confidentiality boundary:** household-level census responses, names of household heads, identifiable household coordinates and other confidential census information must not be copied into Anwani's public or commercial registry. The project must not attempt to reverse-identify census households. Only legally releasable aggregate or generalised geographic material may be considered, subject to KNBS terms and applicable law.

Published 2019 population statistics must retain their reference year and published geographic level. Do not invent village population values by allocating sub-location totals or treating enumeration-area counts as village counts.


### 4.5 Important KNBS clarification: village and enumeration-area crosswalk

A Parliamentary committee report reproducing KNBS evidence records that KNBS described the village as the smallest unit covered on the ground during cartographic mapping and referred to a village as an enumeration area in that explanation. It further states that KNBS identified the administrative unit to which a village/EA belonged and its political unit, including ward.

This is an important lead for a formal KNBS data request. Anwani must request the actual 2019 village-to-EA crosswalk, definitions and geographic outputs, if releasable. It does **not** justify assuming that every dataset or every administrative classification uses village and EA as universally interchangeable concepts. Preserve both identifiers and their relationship exactly as KNBS defines them in each source, with source/version/effective date and a documented crosswalk. Do not expose household-level census records or confidential homestead coordinates.

Reference: Parliamentary Joint JLACs / Committee of the Whole report on the Constitution of Kenya Amendment Bill 2020, paragraph 522, reproducing KNBS's explanation of census cartographic mapping.

### 4.3 County government acquisition

For each county, request:

- County legislation establishing village units and any schedules/maps.
- Official village-unit register and effective dates.
- County sub-county and ward reference registers.
- Available village-unit boundary datasets and their coordinate systems.
- Current village administrator and village council office structure, without collecting unnecessary personal details.
- Any official village/settlement register maintained by county departments.
- Data owner, publication status, licence, reuse permission and update contact.

County village units must not be assumed to be the same as national administrative villages. Store both and create a cross-reference only where supported by evidence.

### 4.4 National administration acquisition

For each county, request the current administrative-unit register and the complete chain of relevant Gazette notices, including establishment, renaming, subdivision, transfer and abolition notices.

The existing registered Ministry of Interior Gazette source SRC-003 is a starting source, not proof that every current village record has been extracted or reconciled. Each notice must be recorded as a distinct source document with its publication date, effective date (if stated), scope, checksum and extraction review.

## 5. Registry data model

The village registry is a separate, versioned geographic dataset. It must not be mixed with the private address-registration database.

### 5.1 Core entities

- `place_identity`: permanent Anwani place ID and stable identity type.
- `place_name`: official name, local/common name, alias, historical name, language, script, source and validity period.
- `classification_membership`: membership in a named classification system, such as national administrative village, county-government village unit or locally recognised settlement.
- `geographic_relationship`: explicit parent/containment/cross-reference relationship to a location, sub-location, ward, sub-county, constituency or county, including evidence and validity period.
- `place_geometry_version`: point, polygon or multipolygon geometry, CRS, precision, capture/derivation method, effective period and provenance.
- `source_record`: authority, document, version, publication date, URL or protected source locator, licence, access restrictions and checksum.
- `evidence_claim`: a source-backed assertion about name, type, parent, boundary, status or other attribute.
- `verification_decision`: reviewer, role, decision, scope, date, reason and supporting evidence.
- `place_event`: append-only creation, correction, merge/split proposal, rename, boundary update, dispute and retirement history.
- `place_relationship`: duplicate candidates, successor/predecessor, nearby-to, contains, overlaps and other explicit relationships.

### 5.2 Identity rules

- Every place receives an opaque, permanent Anwani ID that does not encode its name, county, parent or coordinates.
- IDs survive spelling corrections, boundary updates and administrative reorganisations.
- Do not recycle retired IDs.
- A rename does not create a new identity unless evidence establishes a genuinely different place.
- A village split or merger must preserve predecessor/successor relationships and the historical records.
- Duplicate candidates must be reviewed; never auto-merge by fuzzy name matching alone.
- A place may participate in multiple classification systems simultaneously, but each membership remains separately evidenced.
- Parent relationships must support effective dates and must not assume one hierarchy fits every system.

### 5.3 Names and search

Each place can carry multiple names:
- Official name exactly as published by the source.
- Common/local name.
- Alternative spellings and transliterations.
- Local-language names where verified.
- Historical names and former administrative labels.
- Search aliases and phonetic/transliteration forms.

Preserve the original spelling and source text. Normalised search keys are additional fields, not replacements for the source value. Similar names in different counties or neighbouring administrative areas remain separate identities unless evidence proves otherwise.

### 5.4 Geometry and accuracy

A village may have:
- An authoritative published boundary.
- A boundary digitised from an approved map.
- A community-indicated approximate extent.
- A representative point only.
- No known geometry yet.

Store geometry type, CRS, source, method, scale/resolution, positional accuracy where known, reviewer and confidence. A representative point must never be presented as a village boundary or a household entrance. Overlapping or conflicting boundary evidence is retained and flagged for review; do not force artificial non-overlapping polygons.

## 6. Verification lifecycle

Recommended record-level statuses:

- `DISCOVERED`: a candidate record found in a source; not yet reconciled.
- `PROVISIONAL`: credible evidence exists but identity, classification or parentage is incomplete.
- `SOURCE_VERIFIED`: the source document and extracted assertion have been checked against the original.
- `ADMINISTRATIVELY_CONFIRMED`: the relevant competent office has confirmed the record within its authority.
- `COMMUNITY_CONFIRMED`: local usage or landmarks have been corroborated through a recorded process.
- `SPATIALLY_VERIFIED`: geometry has passed the defined spatial review against appropriate evidence.
- `DISPUTED`: material sources conflict or a challenge is open.
- `RETIRED`: no longer current, retained for historical reference.

These statuses are not a single universal confidence ladder. Store verification dimensions separately where necessary: source authenticity, name, classification, parent relationships, geometry and current administrative status. A record may have an official name verified while its boundary remains unknown.

## 7. API and release behaviour

The first village-registry release should be read-only and provenance-aware.

Planned endpoints (not yet implemented):
- `GET /v1/villages` — paginated village candidates and approved records, filterable by county and classification.
- `GET /v1/villages/{villageId}` — public projection with names, administrative references, status and source metadata.
- `GET /v1/places/search` — search names and aliases, returning candidate confidence and ambiguity.
- `GET /v1/geographies/{id}/children` — explicitly scoped child records where a verified relationship exists.
- `GET /v1/sources/{sourceId}` — allowlisted source metadata only.

Every response must identify dataset release, API version, classification system, verification dimensions and provenance. Public endpoints must exclude personal verifier data, confidential census information, private household locations and restricted source material. Do not expose disputed or provisional records as verified.

## 8. Data ingestion and quality pipeline

1. Register the source and its legal/reuse conditions.
2. Preserve the original source artifact in a controlled evidence store; record checksum and acquisition date.
3. Extract records into a staging area, retaining page/table/feature references and original text.
4. Validate structure, required fields, duplicate source rows and parent references.
5. Reconcile candidate identities across sources without destructive overwrites.
6. Review name, classification, parent relationships and geometry separately.
7. Record conflicts and exceptions; request clarification from the source custodian where needed.
8. Approve only eligible records into a versioned master release.
9. Run reproducible national completeness and integrity reports.
10. Publish only fields whose access and redistribution rights are established.

Automated matching may suggest candidates but cannot make final identity, boundary or official-name decisions.

## 9. Initial pilot and national expansion

The pilot must validate the acquisition and reconciliation process, not claim national coverage prematurely.

Recommended sequence:
1. Complete the national source inventory and identify county-by-county availability.
2. Pilot in Bomet County, while preserving the national schema and source model.
3. Obtain both national-government administrative village evidence and county-government village-unit records where available.
4. Reconcile pilot villages with KNBS cartographic references without importing confidential household data.
5. Validate a sample with the relevant national administration and county offices and local community representatives.
6. Publish a clearly scoped pilot release with gaps and confidence dimensions.
7. Refine the workflow and expand to all 47 counties in controlled batches.

Bomet is a proposed engineering pilot, not an assumption that its records are more complete or that the project has government endorsement.

## 10. Legal, privacy and licensing gates

- No confidential census household data in the public registry.
- No personal verifier/contact data in public endpoints.
- No commercial redistribution before dataset-specific licence review.
- No claim that Anwani is a government register or has government endorsement without a formal agreement.
- No claim that a local/community-confirmed name or boundary is an official legal boundary.
- Apply data minimisation, access controls, retention, correction and audit safeguards to personal information.
- Keep raw source documents and restricted data outside the public repository unless publication and redistribution are explicitly permitted.

## 11. Delivery milestones

### Milestone A — Foundation and source inventory
- Approve this classification and identity model.
- Audit existing 47-county and source registers.
- Build the national source-acquisition tracker.
- Register KNBS cartographic mapping, Ministry of Interior notices and county-government sources with their actual licensing/access status.
- Define the standard source request package.

### Milestone B — National administrative village extraction
- Acquire and catalogue current administrative-unit notices.
- Extract village-level records with Gazette page/notice provenance.
- Validate parent chains and effective dates.
- Record missing and conflicting records as exceptions.

### Milestone C — County village-unit registers
- Acquire county legislation and schedules.
- Extract county village units separately.
- Build evidenced relationships to wards and other systems.

### Milestone D — KNBS cartographic reconciliation
- Obtain permitted maps and metadata.
- Identify village references versus enumeration areas.
- Reconcile without publishing household-level confidential data.

### Milestone E — Pilot gazetteer and API
- Approve pilot master records.
- Implement quality checks and versioned release.
- Publish read-only village lookup/search API.
- Expand county-by-county.

## 12. Acceptance criteria

The national registry is not complete merely because every county has a row. A release must report:
- Number of source documents acquired and reviewed by custodian.
- Number of candidate villages extracted by classification.
- Number with verified parent administrative relationships.
- Number with approved boundary geometry, approximate geometry, point only and no geometry.
- Number of aliases and unresolved name conflicts.
- Number of duplicate candidates and open exceptions.
- County-level source coverage and gaps.
- Licence/access status for every included dataset.
- Independent validation results and release checksum.

No invented villages, no fabricated boundaries, no silent merges, and no unsupported claim of national completeness.
