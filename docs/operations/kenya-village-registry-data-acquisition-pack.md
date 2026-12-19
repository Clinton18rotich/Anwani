# Kenya Village Registry — Official Data Acquisition Pack

**Project:** Anwani Kenya Village Registry  
**Purpose:** Request source records and permission for a public-interest, independently operated digital geographical gazetteer and addressing service.  
**Status:** Draft templates only. No request has been sent and no government endorsement or data-sharing agreement is implied.

## 1. Request to the Kenya National Bureau of Statistics

**To:** Director-General, Kenya National Bureau of Statistics  
**Subject:** Request for access to permitted village-level cartographic reference data and metadata from the 2019 Kenya Population and Housing Census mapping programme

Anwani is developing an independent Kenyan geographical reference and digital addressing platform. We are seeking a formal discussion on access to geographic reference material generated during the 2016–2019 census cartographic mapping programme.

KNBS's published description states that the mapping exercise worked with chiefs, assistant chiefs and village elders to identify village boundaries, while generating enumeration-area maps and collecting GPS information for homesteads and other features. We recognise that census enumeration areas are statistical collection units and are not automatically equivalent to villages.

We respectfully request guidance on whether KNBS can provide, license or authorise access to:

1. A village-name/reference register used during cartographic mapping, if maintained and releasable.
2. Generalised village boundary geometries or other non-confidential village-level geographic reference products, if available.
3. Enumeration-area and sub-location boundary reference layers suitable for lawful cross-reference, with clear warnings that EAs are not village identities.
4. Metadata describing source dates, capture methods, coordinate reference systems, geographic level, accuracy, limitations and change history.
5. Published aggregate population/household statistics at their actual released geographic levels, with reference year and definitions.
6. A village-to-enumeration-area crosswalk or definitions used in the 2019 cartographic exercise, if releasable, including stable identifiers and source/version metadata.
7. A data dictionary and explanation of any village codes or identifiers.
8. Written terms for storage, transformation, derived datasets, attribution, public API display, commercial use and redistribution.

We do **not** request names of household heads, household questionnaires, identifiable household-level census responses, or confidential personal information. We will not attempt to reverse-identify households from census data.

If the requested village-level dataset does not exist as a separate product, we would appreciate a technical meeting to identify lawful alternatives and the appropriate source custodians.

Please advise the required application process, fees (if any), licensing terms and technical contact.

## 2. Request to the Ministry of Interior and National Administration

**To:** Principal Secretary, State Department responsible for Internal Security and National Administration  
**Subject:** Request for current administrative-unit records and guidance on village-level verification

Anwani is building an independent geographic registry to improve the identification of Kenyan villages and the addressing of homes, farms, businesses and public facilities.

We request guidance and access, subject to applicable law and records-access procedures, to:

1. Current national-government administrative-unit registers for counties, national administrative sub-counties, divisions, locations, sub-locations and villages.
2. Gazette notices and amendments establishing, renaming, subdividing, transferring or abolishing the relevant administrative units.
3. Available village name lists and official identifiers, including effective dates and parent administrative relationships.
4. Publicly releasable boundary maps or geographic reference data and their coordinate reference systems.
5. A description of the current administrative hierarchy and the offices responsible for maintaining each level.
6. The official process for validating a village's administrative name and parent location/sub-location.
7. Guidance on appropriate engagement with county commissioners, deputy county commissioners, chiefs, assistant chiefs and recognised national-government village administrative elders.

We seek institutional verification of geographic records, not personal identity data about village elders. Any field verification roster would be handled separately under a documented privacy and consent process.

Please clarify whether the current national village-elder recognition/register programme has a public verification channel or county-level administrative contact point. We do not seek access to national ID numbers, personal phone numbers, payment details or other personal records of elders.

## 3. Request to each County Government

**To:** County Secretary and the County Executive Committee Member responsible for devolution/administration/planning  
**Subject:** Request for county village-unit legislation, registers and geographic reference data

Anwani is developing a national geographic registry that keeps county-government village units distinct from national-government administrative villages and locally recognised settlements.

For **[COUNTY NAME]**, we request:

1. County legislation establishing village units under the County Governments Act, including amendments and schedules.
2. Official village-unit names, identifiers, parent wards/sub-counties and effective dates.
3. Maps or GIS boundary datasets for village units, with coordinate reference system, scale, source date and accuracy metadata.
4. Records of any changes, mergers, splits, renaming or boundary reviews.
5. The official county office responsible for maintaining village-unit registers.
6. Publicly releasable information about village administrators and village councils as institutions (not personal contact details unless expressly authorised).
7. County spatial plans, CIDP annexes or other official maps that provide relevant settlement names or geographic references.
8. Applicable licences, fees, conditions and permissions for storing, transforming, displaying and redistributing the records through an API.

Where the county has not enacted village-unit legislation or does not maintain a separate village-unit register, please confirm that fact and identify the appropriate county administrative/geospatial records custodian. We will not infer county village units from wards or from national-government villages.

## 4. Request to county commissioners' offices / national administration offices

**Purpose:** Local administrative source discovery and verification protocol.

For each county, request an official point of contact and the appropriate procedure for:
- Confirming the current national administrative-unit register.
- Locating gazetted village names and historical changes.
- Establishing the correct chief/assistant chief office responsible for a given location or sub-location.
- Understanding the recognised village-elder structure and the proper institutional channel for local confirmation.
- Referring disputed village names or boundaries to the competent authority.

Do not request personal ID numbers, home addresses, personal telephone numbers or lists of individual elders for ingestion into Anwani. Any individual verifier participation must be voluntary, role-checked and purpose-limited.

## 5. Data acceptance checklist

No dataset enters the production master registry until the following are recorded:

- [ ] Custodian and source authority.
- [ ] Original document or data file and acquisition date.
- [ ] Checksum and immutable source reference.
- [ ] Geographic classification represented.
- [ ] Effective date and publication date, if applicable.
- [ ] Coordinate reference system and geometry type, if applicable.
- [ ] Data dictionary and identifier namespace.
- [ ] Known omissions, scale, positional accuracy and limitations.
- [ ] Licence and permission for storage, transformation, display, API access and commercial reuse.
- [ ] Personal-data and confidentiality assessment.
- [ ] Extraction/review evidence and reviewer.
- [ ] Conflict checks against existing source records.
- [ ] Versioned approval decision.

A letter, email or verbal confirmation that merely identifies a source is not a licence to redistribute it. Keep the source document and reuse permission as separate evidence records.

## 6. Source-specific interpretation safeguards

- A census enumeration area is not automatically a village.
- A national-government administrative village is not automatically a county-government village unit.
- A locally recognised settlement is not automatically a gazetted administrative unit.
- A village elder's local confirmation is evidence of local knowledge, not a substitute for a Gazette notice or county legislation.
- A ward or constituency boundary does not establish a village boundary.
- A representative point is not a boundary polygon or a homestead entrance.
- Census population statistics retain the exact reference year and geographic level published by KNBS.
- No household-level census records or identifiable census coordinates are to be imported into a public addressing database.

## 7. Suggested county acquisition sequence

Use a standard county workstream for every county. Start with Bomet as an engineering pilot, but do not treat Bomet's availability as representative of the whole country.

For each county:
1. Identify the county legal and geospatial custodian.
2. Acquire county village-unit legislation and schedules.
3. Identify national administration source offices and current Gazette notices.
4. Ask KNBS about available releasable village cartographic references.
5. Register every source separately.
6. Extract and reconcile records by classification, not name alone.
7. Resolve conflicts with the competent source authority.
8. Publish only the records whose provenance and reuse permissions are clear.

## 8. Official reference material

- KNBS census cartographic mapping description: https://www.knbs.or.ke/census-cartographic-mapping/
- KNBS 2019 census reports and data tables: https://www.knbs.or.ke/reports/kenya-census-2019/
- KNBS 2019 Census Atlas reference maps: https://repository.knbs.or.ke/entities/publication/e1b6527c-4984-4942-bd2b-45557744ba28
- Kenya Gazette search: https://www.kenyalaw.org/gazettes/
- County Governments Act, 2012: https://ombudsman.go.ke/sites/default/files/2023-09/CountyGovernmentsAct17of2012.pdf
- State Department for Devolution county information: https://www.devolution.go.ke/node/267
- Ministry of Interior and National Administration: https://interior.go.ke/

These are discovery references. Each underlying dataset still requires its own access, provenance and licensing review.


## 9. KNBS submission route, costs and service standards

KNBS's Citizens' Service Delivery Charter distinguishes an ordinary data/information request from a cartographic map request (SRC-047):

- Written data request to the Director General, the KNBS online data-request form, or `datarequest@knbs.or.ke`: the charter lists the request as free, with a 10-working-day service standard.
- Cartographic maps: written request to the Director General; charges apply according to the KNBS Cartographic Products Catalogue; the charter lists a 7-working-day service standard after payment.
- Technical advice/support may attract charges depending on the requested service and an agreed arrangement.

These are service standards, not a promise that KNBS holds the requested village gazetteer, that it will be released, or that commercial reuse will be approved. KNBS says dataset access is governed by its Data Access and Dissemination Policy and evaluated through its request process (SRC-049). Ask KNBS to classify each requested deliverable as an existing public product, cartographic product, restricted dataset, derived product or unavailable record, and quote fees and terms before any paid order is placed.

Official KNBS contacts currently list `datarequest@knbs.or.ke` and the Bomet county office (SRC-048). Verify contact details at submission time. No request has been sent, no fee has been paid and no data-access approval is implied.

## 10. Recommended staged KNBS request

Submit an initial free data/information request asking KNBS to:
1. Confirm whether the 2009 and 2019 cartographic village registers, village boundaries, EA layers and village-to-EA crosswalks still exist.
2. Identify which non-confidential village-level components can be released, and which are restricted or unavailable.
3. Identify the correct cartographic product catalogue entries and provide a written quotation for any map/layer supply.
4. State the licence and commercial API redistribution conditions separately for names, codes, crosswalks, geometries and derived products.
5. Nominate a technical contact for a Bomet pilot and advise whether the Bomet KNBS county office can facilitate technical review.

Only after receiving the written response should Anwani submit a paid cartographic request or sign a licence. Do not order household-level census material. The request expressly excludes personal/household records and exact household coordinates.
