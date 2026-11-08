# KenyaGeo — Shared Spatial Data Model

**Version:** 1.0
**Date:** 2026-11-07
**Status:** Foundational technical specification
**Primary integration client:** FarmDirect

## 1. Purpose

This specification defines the common geographical and spatial data model for KenyaGeo.

The model shall support administrative geography, land parcels, farms, agricultural sites, infrastructure, production activities, assets and historical location relationships.

All supported agricultural activities shall reuse the same geographical foundation.

KenyaGeo shall not maintain separate geographical databases for crops, livestock, beekeeping, aquaculture or other agricultural enterprises.

## 2. Architectural layers

The model is organised into six related layers:

1. Administrative geography.
2. Spatial features.
3. Operational sites and holdings.
4. Agricultural activities.
5. Assets and infrastructure.
6. Historical location relationships.

These layers are related but must not be treated as interchangeable.

For example:
- A ward is an administrative area.
- A parcel is a geographical land unit.
- A farm is an operational holding.
- A greenhouse is an operational facility.
- A crop cycle is an agricultural activity.
- A beehive is an agricultural asset.

## 3. Administrative geography

KenyaGeo shall maintain three independent classifications.

**A. Electoral geography**
- County
- Constituency
- Ward

**B. National government administration**
- County
- National administrative sub-county
- Division
- Location
- Sub-location
- Village

**C. County government administration**
- County
- County-government sub-county
- Ward
- Village unit

Each geographical unit shall have a permanent KenyaGeo ID, official name, parent reference where verified, county reference, source references, verification status and effective dates.

Government-issued codes shall be stored separately from KenyaGeo internal IDs.

Relationships between the three classifications must be explicit and supported by evidence. Similar names alone do not establish that two units are identical.


## 4. Spatial feature layer

A spatial feature represents a physical geographical object or area.

KenyaGeo shall support:

- Point coordinates.
- LineString geometry.
- Polygon boundaries.
- MultiPolygon boundaries.

The standard spatial exchange format shall be GeoJSON using WGS84 (EPSG:4326).

Coordinate order shall be longitude followed by latitude.

### 4.1 Spatial rules

1. A GPS point identifies a position, not a land parcel boundary.
2. A polygon represents a mapped geographical area.
3. A parcel boundary must not be inferred from a single GPS point.
4. Every geometry must have a known coordinate reference system.
5. Capture method, source and positional accuracy should be recorded.
6. Invalid geometries must be rejected or flagged for correction.
7. Changes to boundaries must preserve historical versions.
8. GPS precision must not be confused with legal survey accuracy.
9. A boundary must not be described as legally surveyed without supporting evidence.


## 5. Operational sites and holdings

An operational site identifies where an agricultural operation or facility physically exists.

Supported site types include:

- Farm.
- Agricultural holding.
- Land parcel.
- Production plot.
- Grazing area.
- Livestock holding.
- Dairy unit.
- Poultry house.
- Apiary.
- Fish pond.
- Aquaculture cage.
- Greenhouse.
- Nursery.
- Orchard.
- Irrigation facility.
- Water source.
- Agricultural store.
- Other agricultural facilities.

### 5.1 Site relationships

A farm may contain several parcels, plots and agricultural facilities.

A parcel may support several agricultural activities over time.

An apiary may contain multiple individually identified beehives.

An aquaculture site may contain several ponds or fish cages.

A livestock holding may contain different animal groups and grazing areas.

An operational site may reference one or more spatial features where appropriate.

### 5.2 Site identification

Every operational site shall have:

- A unique identifier.
- A site type.
- An operating owner or organisation reference.
- A spatial feature reference where available.
- Administrative geography references.
- An operational status.
- Verification status.
- Source and evidence references.


## 6. Land and parcel relationships

Land parcel records shall be maintained by the authorised client platform, such as FarmDirect.

KenyaGeo shall provide geographical references, administrative lookup and spatial resolution.

A parcel record may reference:

- Unique client parcel ID.
- One or more spatial features.
- County and other administrative units.
- Parent farm or agricultural holding.
- Related production plots.
- Historical boundary versions.

### 6.1 Ownership distinctions

The system must distinguish between:

- Legal ownership.
- Inheritance claims.
- Tenancy.
- Lease agreements.
- Occupation.
- Operational control.
- Grazing rights.

A parcel's geographical identity must not be confused with legal ownership or title registration.

FarmDirect platform records must not be presented as official title registration or a replacement for Kenya's statutory land registration system.


## 7. Agricultural activity layer

An agricultural activity represents an operation carried out at one or more geographical sites.

Every activity shall have:

- Unique activity identifier.
- Activity type.
- Owner or operator reference.
- Operational site reference.
- Spatial feature reference where applicable.
- Start and end dates.
- Operational status.
- Verification status.
- Source and evidence references.

### 7.1 Crop production

Support:
- Crop type and variety.
- Production plot.
- Planting date.
- Expected maturity date.
- Growing season.
- Irrigation method.
- Input and treatment records.
- Harvest location.
- Production history.

A plot may support several crop cycles over time.

Intercropping must allow multiple crops to reference the same plot during overlapping periods.

### 7.2 Livestock production

Support:
- Species and breed.
- Individual animals or groups.
- Registered holding.
- Grazing areas.
- Owner and keeper references.
- Birth location.
- Current location.
- Movement history.
- Production records.

An animal's permanent identifier must remain unchanged when its location or keeper changes.


### 7.3 Beekeeping and apiculture

Support:
- Apiary locations.
- Individual beehive identifiers.
- Hive GPS positions where available.
- Hive installation dates.
- Hive relocation records.
- Apiary boundaries.
- Hive inspection records.
- Honey production and harvest records.

An apiary may contain multiple individually identified hives.

Moving a hive must create a location-history record.

### 7.4 Aquaculture and fisheries

Support:
- Fish farms.
- Fish ponds.
- Fish tanks.
- Fish cages.
- Aquaculture sites.
- Water bodies.
- Water sources.
- Fish species.
- Stocking records.
- Production cycles.
- Harvest records.

Ponds, cages, tanks and water bodies must be separately identifiable where necessary.

A water source may serve several production sites.

### 7.5 Poultry production

Support:
- Poultry farms.
- Poultry houses.
- Flocks and batches.
- Brooding facilities.
- Layer and broiler units.
- Free-range areas.
- Flock placement and movement history.


### 7.6 Horticulture and protected agriculture

Support:
- Greenhouses.
- Shade houses.
- Nurseries.
- Vegetable production beds.
- Hydroponic facilities.
- Orchards.
- Fruit production areas.
- Mushroom production facilities.

### 7.7 Irrigation and agricultural water infrastructure

Support:
- Dams and reservoirs.
- Water pans and ponds.
- Boreholes and wells.
- Rivers and streams.
- Water tanks.
- Irrigation schemes.
- Irrigation networks.
- Water distribution points.
- Serviced production plots.

A water source may serve multiple agricultural sites.

A production site may receive water from multiple sources.

Water infrastructure must be linked to the operations and plots it serves without assuming they occupy the same location.

### 7.8 Agroforestry and other agricultural enterprises

Support:
- Tree nurseries.
- Tree planting plots.
- Woodlots.
- Farm forests.
- Silvopasture areas.
- Other agricultural production facilities.

New agricultural enterprise types must be accommodated without redesigning the geographical foundation.


## 8. Asset and infrastructure layer

Physical agricultural assets shall have independent identifiers where individual identification is useful.

Examples include:

- Livestock animals.
- Beehives.
- Fish cages.
- Irrigation pumps.
- Water tanks.
- Greenhouse structures.
- Poultry houses.
- Agricultural machinery.
- Storage facilities.

Each asset shall reference its current operational site.

Assets that move between sites must retain their permanent identifiers and historical location records.

Not every asset requires its own GPS coordinates.

Where appropriate, an asset may inherit its location from a verified operational site.

The system must distinguish between:
- Asset identity.
- Asset ownership.
- Asset custody.
- Asset operator.
- Current physical location.


## 9. Location relationship model

The system shall use explicit relationships to connect agricultural records to geographical locations.

Supported relationship types shall include:

- located_at
- operates_at
- grown_on
- planted_on
- kept_at
- grazes_at
- housed_at
- installed_at
- apiary_at
- aquaculture_at
- irrigated_from
- supplied_by
- harvested_at
- stored_at
- moved_from
- moved_to

Each relationship shall record:

- Relationship identifier.
- Subject record identifier and type.
- Location identifier and type.
- Relationship type.
- Effective start date.
- Effective end date, where applicable.
- Date the relationship was recorded.
- Source or supporting evidence.
- Verification status.

A relationship must not imply land ownership.

For example, a livestock keeper may use leased grazing land without owning the land.

One agricultural activity may be linked to multiple locations where its operations require them.


## 10. Historical location management

The system shall preserve historical location relationships.

When an asset or activity changes location:

1. Preserve the previous location relationship.
2. Record the effective end date of the previous relationship.
3. Create a new relationship for the new location.
4. Record when the change was entered into the system.
5. Preserve the evidence and verification status.

Historical records shall not be silently overwritten or deleted.

The system shall distinguish between:

- Effective time: when a location relationship was true in the real world.
- Record time: when the system received or recorded that information.

This distinction supports late reporting, corrections, audits and historical analysis.

The system must support queries for both current and historical locations.


## 11. Administrative geography resolution

The system shall support resolving geographical points and boundaries against verified administrative boundary datasets.

Where reliable boundary data exists, the system may determine:

- County.
- Constituency.
- Electoral ward.
- National government administrative sub-county.
- Division.
- Location.
- Sub-location.
- Village, where verified geographical data exists.

Every resolution shall record:

- Input coordinates or geometry.
- Resulting administrative unit identifiers.
- Boundary dataset and version used.
- Resolution method.
- Resolution date.
- Confidence or verification status.

The system shall not invent administrative relationships where boundary evidence is unavailable.

If a point cannot be reliably assigned to a lower administrative unit, that level shall remain unresolved.

Manual location entry shall be supported as a fallback, clearly marked as unverified until validated.

Electoral, national government and county government administrative classifications must remain distinct during resolution.


## 12. Identifiers and ownership boundaries

KenyaGeo shall issue and manage stable identifiers for its geographical reference entities.

These may include:
- Counties.
- Constituencies.
- Electoral wards.
- Administrative units.
- Villages.
- Verified geographical sites.
- Other shared geographical reference entities.

External platforms shall retain ownership and control of their own operational records and identifiers.

For FarmDirect:
- FarmDirect owns farmer records.
- FarmDirect owns land parcel records.
- FarmDirect owns livestock passports.
- FarmDirect owns crop production records.
- FarmDirect owns apiary and aquaculture operational records.
- FarmDirect owns asset ownership and custody records.
- FarmDirect owns agricultural transaction records.

KenyaGeo shall provide geographical reference identifiers and spatial services without taking ownership of client operational records.

External identifiers may be mapped to KenyaGeo identifiers through explicit, documented relationships.

Identifiers must remain stable when names, boundaries or administrative classifications change.


## 13. Verification and data provenance

Every geographical record and location relationship shall have a verification status.

Supported statuses:

- verified
- provisional
- disputed
- unresolved

Verification shall apply to the specific record, geometry or relationship being assessed.

A verified county name does not automatically make every associated boundary or lower administrative unit verified.

The system shall preserve:

- Original information source.
- Source document or dataset identifier.
- Evidence reference.
- Verification method.
- Verification date.
- Verifying organisation or authorised actor.
- Record creation date.
- Subsequent corrections and verification history.

Information without sufficient supporting evidence shall remain provisional or unresolved.

Conflicting sources shall be recorded and investigated rather than silently combined.

A correction shall preserve the previous value and its provenance.


## 14. Privacy and security

The system shall protect sensitive geographical and agricultural information.

Requirements:

- Apply role-based access controls.
- Restrict access to exact farm and parcel coordinates.
- Protect livestock, apiary, aquaculture and infrastructure locations.
- Require appropriate authorisation before sharing private location data.
- Support consent-based location disclosure.
- Use approximate locations for public listings by default.
- Allow authorised users to access more precise locations where operationally necessary.
- Record access to sensitive geographical records.
- Protect location history against unauthorised modification.
- Apply secure data transmission and storage practices.

Public geographical lookup shall not automatically expose private farm or asset coordinates.

Client platforms shall remain responsible for obtaining the necessary permissions to collect and share their operational location data.


## 15. Data exchange and API compatibility

KenyaGeo shall expose geographical reference data through documented, versioned interfaces.

The system shall support:

- JSON responses.
- GeoJSON for supported spatial features.
- Stable geographical identifiers.
- Administrative hierarchy lookup.
- Coordinate-based geographical resolution.
- Location search and validation.
- Spatial boundary retrieval where licensing permits.
- Verification and provenance metadata.
- Historical and version-aware data access.

API resources shall distinguish between geographical reference entities and client-owned operational records.

External platforms shall reference KenyaGeo identifiers rather than independently recreating geographical hierarchies.

API changes shall be versioned and documented to protect existing integrations.

Data exports shall respect source licensing, privacy restrictions and redistribution permissions.


## 16. Validation requirements

The system shall validate geographical records and location relationships before accepting them as verified.

Validation shall check:

- Every referenced geographical identifier exists.
- Every relationship has a valid subject and location.
- Entity types match the relationship being created.
- Coordinates fall within valid geographic ranges.
- Geometry is structurally valid.
- Administrative assignments have supporting boundary evidence.
- Historical effective dates do not create unexplained overlaps or contradictions.
- Source references resolve to registered provenance records.
- Verification statuses use approved values.
- Private coordinates are not exposed through unauthorised public responses.

Validation failures shall produce clear error messages.

Unverified information may be retained with an appropriate status where policy permits, but shall not be presented as verified.


## 17. Extensibility

The spatial data model shall support future expansion.

New geographical entities, agricultural enterprises, assets and relationship types shall be accommodated through controlled extensions.

Extensions must:

- Use stable identifiers.
- Define entity types and their meanings.
- Define valid geographical relationships.
- Preserve source provenance.
- Include verification requirements.
- Maintain compatibility with existing API versions where possible.
- Avoid duplicating existing geographical reference entities.

The model shall not assume that all future agricultural activities are already known.

New enterprise types must be linkable to their actual operational sites without changing the core geographical hierarchy.


## 18. Implementation sequence

Implementation shall proceed in controlled stages.

Stage 1: Establish the geographical reference foundation.
- Verify the master county register.
- Establish administrative classification datasets.
- Maintain source and licensing metadata.

Stage 2: Establish spatial capabilities.
- Define point, line and polygon storage.
- Establish coordinate reference system rules.
- Introduce spatial validation.

Stage 3: Establish location relationships.
- Implement stable identifiers.
- Implement current and historical relationships.
- Introduce verification and provenance controls.

Stage 4: Establish agricultural integration interfaces.
- Expose location lookup and resolution.
- Support plots, livestock holdings, apiaries and aquaculture sites.
- Support other agricultural activities and assets.

Stage 5: Establish security and commercial delivery.
- Implement access controls.
- Implement API versioning.
- Enforce licensing and data-sharing rules.
- Prepare documented data exports and enterprise services.

Each stage shall be tested before progression to the next stage.


## 19. Acceptance criteria

The shared spatial data model shall be accepted when:

1. All 47 counties can be referenced through stable KenyaGeo identifiers.
2. Electoral, national government and county government classifications remain distinct.
3. Supported administrative units have traceable sources and verification statuses.
4. Geographical points and boundaries can be represented.
5. Agricultural plots and operational sites can be linked to geographical references.
6. Crops and production cycles can be linked to actual production plots.
7. Livestock can be linked to holdings, grazing areas and current locations.
8. Beehives and apiaries can be individually identified and geographically linked.
9. Fish ponds, cages and other aquaculture sites can be geographically linked.
10. Poultry, horticulture, irrigation and agroforestry operations can be supported.
11. Physical assets can retain their identities and location histories.
12. Location changes preserve historical relationships.
13. Administrative resolution uses verified geographical evidence.
14. Provenance and verification information are retained.
15. Sensitive location information is protected.
16. External platforms can consume documented, versioned interfaces.
17. New agricultural enterprise types can be added without redesigning the foundation.

The model shall not be declared production-ready solely because its documentation is complete.


## 20. Implementation status

Current status: DESIGN SPECIFICATION CREATED.

Completed:
- Shared geographical reference architecture defined.
- Administrative classification separation established.
- Agricultural enterprise coverage defined.
- Asset identity and location relationships defined.
- Historical location requirements defined.
- Verification and provenance requirements defined.
- Privacy and security requirements defined.
- API and data exchange requirements defined.

Pending:
- Spatial database implementation.
- Geometry and coordinate validation.
- Agricultural location relationship implementation.
- Administrative boundary datasets and resolution.
- Historical location service.
- API implementation and testing.
- FarmDirect integration.
- Security and licensing verification.

Documentation completion does not constitute implementation or production readiness.


## 21. Agricultural module boundaries

KenyaGeo shall provide shared geographical infrastructure without merging the business modules of external agricultural platforms.

FarmDirect shall maintain specialised agricultural modules, including:

- Crop production and marketplace.
- Livestock management and marketplace.
- Fish farming, aquaculture and fisheries.
- Beekeeping and apiary management.
- Poultry production.
- Other agricultural enterprises.

Each module shall retain its own operational records, business rules, workflows and marketplace functions.

All modules shall consume the same KenyaGeo geographical reference and spatial services.

A geographical location may be referenced by multiple independent modules without duplicating the underlying geographical entity.

KenyaGeo shall not assume ownership of external marketplace listings, production records or transactions.

