# 2009 census village-level evidence and acquisition plan

**Conclusion:** The 2009 Kenya Population and Housing Census did capture village as a geographic descriptor and maintained a village/Enumeration Area (EA) cartographic frame. The public Volume 1A tables, however, are described as published at sub-location and higher administrative levels. Village/EA-level processed material was not generally published in those public tables and requires a formal KNBS data-access request.

## Evidence

- **SRC-037 — Census GIS methodology:** The Kenyan census methodology paper says processed census data existed at EA level, while published results were usually tabulated by the administrative hierarchy. It explicitly says unpublished EA/Village-level data could be accessed through KNBS offices. It describes compiling an inventory of administrative areas, villages and EAs, assigning geographic codes, and using assistant chiefs and village elders to update village and EA boundaries.
- **SRC-038 — Questionnaire:** The reproduced 2009 questionnaire includes a Village field alongside Province, District, Division, Location, Sub-location, EA number/type/status, Constituency, Ward and Estate. This proves the field was captured, not that all village names were standardised or publicly released.
- **SRC-039 — Volume 1A:** The official publication description identifies published tables for sub-locations, locations, divisions, districts and provinces, not villages.
- **SRC-040 — Kenya Population Atlas:** The KNBS repository describes the atlas as using 2009 boundaries and units, including 158 districts and 7,149 sub-locations. Its stated CC BY-NC 4.0 licence prohibits assuming commercial reuse rights.

## What this means

The 2009 census is potentially one of the strongest historical sources for reconstructing Kenya's village geography. It may provide a village inventory, village-to-EA association, geographic codes and cartographic boundaries/maps. But we have not yet obtained the underlying national register or digital geometries, so we must not claim that the data is already in hand.

The old constitutional/administrative context does not itself prove the data is public. Village elders and village-level administration were part of the census mapping workflow, but legal classification and administrative parentage must be validated against the relevant law and date.

## Formal KNBS request — 2009 historical cartographic frame

Request the releasable 2009 census geographic frame and village/EA crosswalk, specifically:

1. National village inventory used during 2009 census cartographic mapping, with exact source spelling and geographic codes.
2. Village-to-Enumeration-Area crosswalk, including one-to-many and many-to-one relationships where they existed.
3. EA codes, EA type/status and parent administrative codes as at the 2009 reference date.
4. Digital EA and village boundary files/maps, coordinate reference systems, scale/accuracy metadata and map sheet indexes.
5. Definitions used for village, estate, settlement, EA and administrative unit; rules used to distinguish village from estate in urban settings.
6. Geographic code dictionaries, code-change logs, boundary amendments and archived versions.
7. Metadata on who compiled/verified village names and boundaries and the role of chiefs, assistant chiefs, village elders and estate chairpersons.
8. Current access, licensing, attribution, redistribution and commercial-use terms for raw data, derived data and geometries.
9. Any non-confidential extracts that can be released under the Statistics Act and applicable confidentiality safeguards.

Do **not** request household names, household-head identities, questionnaires, individual records or identifiable household coordinates. Ask for the geographic frame and non-personal village/EA metadata only.

## Integration policy

- Import as a **historical 2009 observation**, not automatically as a current village register.
- Preserve original codes and names exactly; assign Anwani IDs separately.
- Keep village, estate, settlement and EA as distinct feature classes.
- Treat an EA as a census reporting area, not a village.
- Link village-to-EA only through KNBS-provided crosswalks or documented source evidence.
- Store geometry date, source, CRS, scale/accuracy and licence.
- Compare against 2019 census cartographic records and current county/national registers; preserve changes and aliases rather than overwriting history.
- Restrict confidential census data; only ingest appropriately released geographic information.
