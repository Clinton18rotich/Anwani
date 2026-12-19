# KNBS village coverage, administrative crosswalk and precision evidence

**New sources:** SRC-045 and SRC-046.

## 1. Parliamentary record of KNBS evidence

Paragraphs 522–523 of the Joint National Assembly/Senate Committee Report on the Constitution of Kenya (Amendment) Bill, 2020 records KNBS evidence that its census cartographic mapping exercise covers every village and records which administrative unit a village belongs to, enabling a relationship to be identified from sub-location, location and division to national level and also to the political ward (SRC-045).

This describes a geographic crosswalk KNBS can maintain; it is not the underlying data release. The report uses the phrase village (enumeration area) in summarising KNBS evidence. Anwani must not collapse the two feature classes: KNBS census publications separately explain that an EA can contain one village, multiple villages or part of a village.

## 2. 2019 mapping precision

KNBS's 2019 analytical report methodology says GPS coordinates for homesteads, households and other points of interest were captured with stated accuracy of approximately ±5 metres. EA maps were developed over aerial photographs and satellite imagery no more than six months old at field collection (SRC-046).

This is not a blanket guarantee for every coordinate or village boundary. It also does not grant permission to release household-level coordinates. Anwani must not request or ingest identifiable household locations.

## 3. 2009 cartographic scale

KNBS's 2009 census methodology says cartographic mapping visited over 7,000 sub-locations and over 100,000 villages nationally to compile EA maps (SRC-037). This is evidence that a broad historical village cartographic frame existed, not a current village count or proof that a complete gazetteer is publicly downloadable.

## 4. Exact KNBS deliverables to request

Request two distinct historical snapshots (2009 and 2019) and a current non-confidential administrative crosswalk:
- village gazetteer with original spelling, source codes, classification and reference date;
- village-to-EA crosswalk, including one-to-many and many-to-one relationships;
- village boundary polygons or documented boundary representations, with CRS, scale, positional accuracy, method and validity period;
- EA polygons and code dictionary, clearly labelled as census units;
- village-to-sub-location/location/division/district (historical) and village-to-current administrative-unit relationships;
- village-to-ward political crosswalk and its reference date;
- aliases, renamed/split/merged/retired unit history;
- map sheets, indexes, metadata, update logs and data dictionary;
- licence and permitted use separately for names, codes, crosswalks, boundaries, maps and derived data;
- a named technical contact and process for controlled access to non-public but releasable geographic layers.

Do not request household names, household-head names, individual records, questionnaire responses, personal identifiers or exact household GPS points. Ask KNBS to provide a privacy-screened village-level product.

## 5. Anwani data rules

- Store VILLAGE and ENUMERATION_AREA as different feature types.
- Store a sourced VILLAGE_TO_EA relationship with cardinality and validity dates; never assume a one-to-one mapping.
- Preserve historical and current administrative hierarchies in separate versioned namespaces.
- Keep political ward membership separate from administrative parentage.
- Record mapping accuracy as source metadata, not as guaranteed accuracy for every geometry.
- Never expose confidential census household data through Anwani APIs.
- Do not import census source IDs as Anwani permanent IDs; use them as source identifiers.
- Require explicit licence review before commercial redistribution or use.

## 6. Bomet pilot extraction plan

When KNBS releases the data, first load a quarantined source snapshot for Bomet:
1. Validate file integrity, schema, coordinate reference system, code uniqueness and source release.
2. Count villages, EAs and relationships independently; do not force counts to match.
3. Inspect a sample of village-to-EA cardinalities and exceptions.
4. Compare 2009 to 2019 using names and codes as evidence, not automatic identity.
5. Compare against current Bomet county and national-government records.
6. Send unresolved parentage, boundary and spelling cases for competent-authority/community review.
7. Promote only appropriately licensed, supported records through the staged verification workflow.
