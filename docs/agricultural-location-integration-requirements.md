# KenyaGeo — Agricultural Location Integration Requirements

**Document:** Agricultural Location Integration Requirements  
**Version:** 1.0  
**Date:** 2026-11-07  
**Status:** Foundational architecture requirement  
**Primary integration client:** FarmDirect

## 1. Purpose

KenyaGeo shall provide shared geographical infrastructure that allows FarmDirect and other authorised platforms to associate agricultural activities, production, assets and operations with their actual geographical locations.

Location is a platform-wide capability, not a feature restricted to farmer registration, land registration or livestock registration.

Every agricultural activity that has a physical operating location shall be capable of referencing that location through the shared geographical service.

## 2. Core architectural principle

An agricultural activity must reference its actual operating location, not merely the residential address of its owner.

A farmer may:
- Live in one county.
- Own land in another county.
- Lease a separate production plot.
- Keep livestock on rented grazing land.
- Maintain apiaries at several locations.
- Operate fish ponds supplied by a separate water source.

The system must represent these relationships independently and accurately.

## 3. Agricultural activity coverage

The location architecture shall support, at minimum:

### 3.1 Crop production
- Individual farms and agricultural holdings.
- Individual production plots and fields.
- Crop type and variety.
- Planting and growing cycles.
- Nursery and seedling production sites.
- Greenhouses and protected cultivation.
- Orchards and permanent crops.
- Irrigated and rain-fed production areas.
- Harvest locations and production history.

Each crop production cycle shall reference the plot on which it is grown. A plot may support multiple crops and production cycles over time.

### 3.2 Livestock production
- Individual animals and animal groups.
- Registered livestock holdings and premises.
- Grazing areas and paddocks.
- Dairy units and milking facilities.
- Poultry houses and flock locations.
- Pig units and other livestock facilities.
- Animal birth and current locations.
- Animal movement and transfer history.

An animal's permanent identity must not change when it moves between holdings.

Owner, keeper, holding, grazing area and animal location must be represented as distinct relationships.

### 3.3 Beekeeping and apiculture
- Apiaries and beekeeping sites.
- Individual hive locations.
- Unique hive identifiers.
- Hive groups and apiary boundaries.
- Hive installation and removal dates.
- Apiary relocation history.
- Honey production and harvest records.

A hive must be associated with its actual apiary location. Moving a hive must create a location-history record rather than overwrite its previous location.

### 3.4 Aquaculture and fisheries
- Fish ponds.
- Fish tanks and recirculating aquaculture systems.
- Fish cages and cage locations.
- Aquaculture farms.
- Water bodies and production sites.
- Water sources and supply infrastructure.
- Stocking, harvesting and production cycles.
- Site relocation and operational history.

Pond, cage, water body and aquaculture holding must be separately identifiable where applicable.

### 3.5 Poultry production
- Poultry farms and holdings.
- Poultry houses.
- Individual flocks and batches.
- Brooding and rearing facilities.
- Layer and broiler production units.
- Free-range and outdoor areas.
- Flock placement and movement history.

### 3.6 Horticulture and protected agriculture
- Greenhouses.
- Shade houses.
- Nursery beds.
- Vegetable production beds.
- Hydroponic and other controlled-environment facilities.
- Orchard blocks.
- Fruit production areas.
- Mushroom production facilities.

### 3.7 Irrigation and agricultural water infrastructure
- Dams and farm reservoirs.
- Water pans and ponds.
- Boreholes and wells.
- Rivers, streams and other water sources.
- Water tanks.
- Irrigation schemes and networks.
- Irrigation equipment and serviced plots.
- Water abstraction and distribution points.

Water infrastructure shall be linked to the agricultural operations and plots it serves, without assuming that the water source and production plot occupy the same location.

### 3.8 Agroforestry and other agricultural enterprises
- Tree nurseries.
- Tree planting plots.
- Woodlots and farm forests.
- Silvopasture areas.
- Mushroom farms.
- Other agricultural production facilities.
- Future agricultural enterprise types.

The architecture must allow new activity types without redesigning the shared geographical foundation.

## 4. Shared Anwani geography and location services

Anwani shall grow beyond a static geographical reference database into an independent, reusable location-services platform for authorised client applications, institutions and developers. It shall provide both authoritative reference data and practical location resolution and search services through documented APIs.

The service shall support:

1. County identification.
2. Electoral constituency identification.
3. Electoral ward identification.
4. National government administrative units.
5. Verified locations and sub-locations.
6. Verified villages where reliable records exist.
7. Geographic coordinate validation.
8. Point-to-area resolution where reliable boundary data exists.
9. Geographic boundary references where available.
10. Historical administrative geography.
11. Source attribution and verification status.
12. Manual location resolution where official data is incomplete.
13. Forward geocoding of structured and free-text addresses/place descriptions, with confidence, candidate matches and provenance.
14. Reverse geocoding of coordinates into candidate place and administrative descriptions, with precision limitations clearly stated.
15. Place search, suggestions and autocomplete.
16. Privacy-aware nearby/proximity search and distance calculations.
17. Search of approved points of interest and facilities where source and licensing permit.
18. Routing, road-network distance and travel-time estimates as a later, separately validated capability.

Electoral, national government and county government classifications must remain separate.

The system must never assume that similarly named administrative units are identical.

## 5. FarmDirect ownership of operational records

KenyaGeo shall provide geographical identities, reference data and authorised geographical resolution.

FarmDirect shall own its operational agricultural records, including:

- Farm and parcel records.
- Agricultural activity records.
- Crop production cycles.
- Livestock passports.
- Apiary and hive records.
- Fish pond and aquaculture records.
- Poultry and flock records.
- Irrigation infrastructure records.
- Ownership, keeper and operator relationships.
- Production and harvest records.
- Movement and location histories.
- Evidence, verification and transaction records.

KenyaGeo must not become the owner of FarmDirect's private agricultural or ownership records.

## 6. Location relationship model

Each agricultural activity shall be linked to an identifiable operational site.

Depending on the activity, the relationship may reference:

- A farm or agricultural holding.
- A land parcel.
- A production plot.
- A livestock holding.
- A grazing area.
- An apiary.
- A fish pond or cage.
- A poultry house.
- A greenhouse or nursery.
- A water body or water infrastructure site.
- Another registered operational facility.

An activity may have several locations over its lifetime. The system must support multiple location relationships and dated location history.

## 7. Spatial data requirements

Where appropriate and available, location records shall support:

- Latitude and longitude.
- Geographic coordinate reference system.
- Point geometry.
- Polygon boundaries.
- Multi-polygon boundaries.
- Line geometry for relevant infrastructure.
- Boundary source and provenance.
- Spatial accuracy or estimated precision.
- Capture date.
- Verification status.
- Effective dates.

A point coordinate must not be treated as a verified parcel boundary.

A location must not be automatically assigned to an administrative unit unless the required boundary data is sufficiently reliable.

Where spatial resolution is uncertain, the result shall be marked unresolved, provisional or disputed and referred for manual verification.

## 8. Historical location records

Location changes must preserve history.

Examples include:

- A crop cycle moving to another plot.
- A herd moving to a different holding.
- An animal transferred to another keeper.
- Beehives relocated to another apiary.
- Fish cages moved within a water body.
- Irrigation infrastructure extended to additional plots.

Historical records shall preserve the previous location, new location, effective date, recording date, source and authorising actor where applicable.

A new location must not silently overwrite historical location information.

## 9. Verification and data quality

Geographical and operational records must distinguish between:

- `verified`
- `provisional`
- `disputed`
- `unresolved`

Verification of an administrative area does not automatically verify a parcel, farm, animal, hive, pond or production site.

Each verification decision must identify what was verified, the evidence used, the verifying authority or actor, and the verification date.

Missing villages, sub-locations or boundaries must not be invented.

Manual fallback must be available where authoritative geographical records are unavailable.

## 10. Privacy and access control

Exact farm, parcel, livestock and infrastructure coordinates are sensitive operational information.

The system shall apply:
- Role-based access.
- Permission-based location disclosure.
- Owner and operator consent where required.
- Restricted access to exact coordinates.
- Audit logs for sensitive location access.
- Generalised location display for public listings by default.

Public marketplace listings must not expose exact parcel boundaries, livestock holding coordinates, apiary positions or other sensitive locations unless disclosure is explicitly authorised.

## 11. Land and legal registration distinction

FarmDirect may maintain platform parcel records, geographical descriptions, ownership claims and supporting documents.

Such platform records must not be represented as official title registration or a replacement for Kenya's statutory land registration system.

Legal ownership, occupation, tenancy, lease, custody and operational control must be represented as distinct relationships.

KenyaGeo supplies geography; it does not determine legal ownership.

## 12. API integration requirements

The future Anwani API should support:

- Administrative unit lookup.
- Administrative hierarchy lookup.
- Coordinate validation.
- Point-to-administrative-area resolution.
- Boundary retrieval where licensed and available.
- Forward and reverse geocoding with confidence and provenance.
- Place/address search, suggestions and autocomplete.
- Privacy-aware nearby/proximity search and distance calculations.
- Approved points-of-interest and facility discovery.
- Location search and matching.
- Historical geography lookup.
- Source and verification metadata retrieval.

FarmDirect shall maintain its own parcel, activity and asset identifiers while referencing KenyaGeo geographical identifiers.

API responses must communicate verification status and data provenance.

## 13. Extensibility

The architecture must support additional agricultural activities without requiring a new administrative geography database for each activity.

New activity types should be able to reuse the same geographical references, spatial capabilities, verification framework and historical location mechanisms.

The design must also accommodate future authorised client platforms outside FarmDirect.

## 14. Commercial and licensing requirements

KenyaGeo shall maintain source attribution and applicable reuse restrictions for all geographical datasets.

Commercial distribution must respect source licences and government data reuse conditions.

The commercial value of KenyaGeo may include its software, API, normalisation, validation, verification workflows, spatial services, historical records and licensed value-added datasets.

The project must not claim exclusive ownership of public geographical facts.

## 15. Acceptance criteria

The architecture will be considered compliant when:

1. All supported agricultural activity types can reference actual operational locations.
2. Multiple activities can reference the same farm or plot without duplicating geography.
3. One activity can reference multiple locations where operationally necessary.
4. Administrative classifications remain distinct and source-backed.
5. Coordinates can be resolved only against sufficiently reliable boundary data.
6. Missing geographical records have a controlled manual fallback.
7. Location changes preserve historical records.
8. Verification status and provenance are available.
9. Exact coordinates are protected by access controls.
10. FarmDirect owns its operational records while KenyaGeo supplies shared geographical infrastructure.
11. New agricultural activity types can reuse the same architecture.
12. Other authorised platforms can use the same geographical service.

## 16. Implementation status

This document establishes the architectural requirement. It does not claim that all datasets, boundary layers, APIs or integrations have already been implemented.

Implementation shall proceed in stages:

1. Complete and validate the Kenyan administrative geography.
2. Establish source-backed geographic identifiers and relationships.
3. Define the common spatial and location-reference model.
4. Define the agricultural site and activity integration contracts.
5. Design and validate the KenyaGeo API.
6. Integrate FarmDirect without disrupting its existing services.
7. Test all agricultural modules against the shared geography service.

**End of document.**
