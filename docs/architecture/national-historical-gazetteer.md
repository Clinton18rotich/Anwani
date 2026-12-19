# Anwani National Historical Gazetteer

**Status:** Foundation and staging contract only. No national place records have been imported or verified.

## Purpose

The National Historical Gazetteer is the evidence-controlled catalogue of identifiable places and source observations across Kenya. It will connect present and historical administrative geography, village references, community settlements, electoral geography and census cartography without treating those systems as one hierarchy.

The gazetteer is not a single flat list of village names. It must preserve the identity and source classification of each record, its parent references, historical names, validity dates, source documents, geometry provenance and the status of every proposed relationship.

## Separate source namespaces

The first ingestion layer preserves records in their original source namespace:

- National-government registers: counties, sub-counties, divisions, locations, sub-locations and administrative villages.
- County-government registers: county sub-counties, wards, village units, zones and areas, as defined by applicable county instruments.
- Census cartography: enumeration areas and separately identified census village references.
- Electoral registers: constituencies and electoral wards.
- Local/community records: locally recognised settlement names and evidence, not automatically legal administrative units.
- Operational staffing records: recruitment and staffing-area references, not automatically legal administrative units.
- Historical Gazette notices: dated source evidence for creation, renaming, transfer, boundary adjustment, abolition or other administrative changes.

Classification must be supported by the source itself and its legal/administrative context. A census enumeration area may contain a village, multiple villages or part of a village. It must not be silently converted into a village identity. Likewise, a staffing area is not proof of a sub-location or village unit.

## Source observation contract

The staging record contract is `data/schemas/national-gazetteer-source-record.schema.json`; the empty registry is `data/staging/national-historical-gazetteer.json`; and the capture template is `data/staging/national-gazetteer-source-records.csv`.

Each source observation preserves:
- source-system record reference and registered source ID;
- source namespace and explicit record classification;
- original source spelling, language where known and source parent references;
- source status, effective dates and capture timestamp;
- precise page, Gazette notice, clause, register row or other evidence location;
- separate geometry reference and geometry-source provenance;
- privacy and licence assessments.

Duplicate source record references are rejected. Similar names are not merged. Geometry is never inferred from names, staffing schedules, centroids, census counts or device GPS. Household-level census data and personal household coordinates are excluded from this registry.

## Identity promotion

Source observations are not permanent Anwani identities. The staging registry does not assign `ANW-` IDs. A candidate may be promoted only after:
1. source and licence verification;
2. classification and competent custodian review;
3. duplicate and identity assessment using more than name similarity;
4. parent-reference and historical validity review;
5. privacy and publication review;
6. a documented decision with reviewer role and timestamp.

A record may remain disputed or unresolved. It is better to preserve two uncertain candidates than to merge distinct villages incorrectly.

## Cross-system relationships

Crosswalk relationships are managed separately under `docs/architecture/admin-geography-crosswalk.md`. They require explicit relationship type, valid time, recorded time, method, evidence, status and review. The gazetteer source registry does not embed an unreviewed crosswalk.

Historical events are managed under `docs/architecture/historical-place-identity.md`. A historical rename preserves identity; a split or merger may involve multiple permanent identities. The historical graph must preserve branches and uncertainty and must never automatically redirect a current address or delivery.

## National acquisition and pilot sequencing

1. Obtain KNBS and Ministry of Interior source catalogue information and written data/licence terms.
2. Acquire county-government registers and instruments county by county.
3. Start source-by-source reconciliation with Bomet, keeping existing conflicting counts and staffing observations as discovery evidence only.
4. Extract source rows into staging with page-level provenance.
5. Review identity and administrative classification before promotion.
6. Publish only permitted, reviewed fields and clearly state geographic coverage and release date.

The 2009 and 2019 census mapping material may help identify village and enumeration-area reference structures, but census EA polygons and confidential household-level information must remain distinct. The existence of a census mapping workflow does not mean that the underlying village register or geometry is publicly downloadable or licensed for commercial redistribution.

## Current implementation boundary

The repository currently contains an empty registry, a JSON Schema contract, a CSV capture template and a validator integrated into the data-quality workflow. It contains **zero** national gazetteer source records and makes **no** national village coverage claim. It does not yet provide a public gazetteer API, a live national spatial database, nationwide geocoding or verified village boundaries.
