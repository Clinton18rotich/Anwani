# 2019 census village mapping — evidence and KNBS request

**Conclusion:** The 2019 census cartographic exercise explicitly mapped village boundaries with local administration and captured GPS locations of homesteads/households for census operations. The public documentation does not establish that KNBS may release the underlying village boundary layer or household points. Anwani should request a non-confidential village gazetteer/crosswalk and village-level boundary products, with household points excluded unless KNBS confirms a lawful, anonymised, releasable product.

## Evidence

- **SRC-041 — KNBS Census Cartographic Mapping (2017):** KNBS says its staff worked with chiefs, assistant chiefs and village elders to identify village boundaries and chronologically list homesteads and households. It expressly says household names and household-head names were collected confidentially under the Statistics Act.
- **SRC-042 — KNBS GIS methodology for 2019 census:** KNBS describes mobile mapping, GPS capture of homesteads, households and other features, satellite imagery in rural areas, aerial photographs in urban areas, and digitised sub-location and EA maps.
- **SRC-043 — 2019 Census Volume III:** An EA averages about 100 households (roughly 50–149), but may be one village, a group of villages or part of a village. An EA polygon is therefore not a village polygon by default.
- **SRC-044 — 2009 KeNADA catalogue:** Confirms whole-country coverage and EA as geographic unit, but catalogue metadata is not a downloadable village register.

## Request to KNBS — 2019 cartographic village layer

Request a formal data-access discussion and the following non-confidential outputs:

1. National village gazetteer as used for 2019 cartographic mapping, with original spelling, identifiers/codes and county/sub-county/location/sub-location references where maintained.
2. Village boundary polygons or other village boundary representations, including source date, CRS, scale, positional accuracy, digitisation method and boundary confidence.
3. Village-to-EA crosswalk, preserving one-to-many/many-to-one relationships and the exact reference date.
4. EA map index, EA codes and non-personal administrative parent codes.
5. A public/releasable version of any homestead-density or settlement layer that does not expose identifiable household or person locations.
6. Gazetteer and boundary revision history between 2009 and 2019, including renamed, split, merged or retired villages.
7. Definitions used for village, estate, settlement, homestead, urban neighbourhood and EA.
8. Data dictionary, code lists, metadata standards and source provenance.
9. Licence, attribution, redistribution, derivative-work and commercial-use conditions for each dataset separately.
10. The process for requesting access to non-public records and any applicable fees or approvals.

**Explicit exclusions:** household names, household-head names, personal identifiers, household questionnaires, household-level coordinates, exact household locations, and any record that could identify a person or household. Do not ask KNBS to disclose confidential enumeration data.

## Reconciliation model

Keep separate temporal snapshots:
- 2009 census geographic frame;
- 2019 census geographic frame;
- current national administrative units;
- current county village units;
- locally recognised settlements.

Anwani permanent place IDs are independent of KNBS codes. Store KNBS codes as source identifiers with validity dates. Do not overwrite older names or boundaries. A split/merge is a versioned relationship, not an identity rewrite.

A village boundary can be accepted only when KNBS or the competent administrative custodian confirms that the geometry represents a village rather than an EA, sub-location, ward, or settlement approximation.

## Practical pilot

Use Bomet as the pilot:
1. Request 2009 and 2019 Bomet village gazetteers and boundary products.
2. Obtain the source data dictionary and licence before ingestion.
3. Compare village names/codes across census years without auto-merging.
4. Match candidates to Bomet county village records and national administrative references only where documentary evidence supports the relationship.
5. Publish no unverified names/geometry; retain exceptions for local confirmation by the relevant administrative office and community representatives.
