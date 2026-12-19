# Bomet administrative framework — source-backed staging

This file captures only the five sub-county/constituency group headings and 25 ward names as displayed by the County Government of Bomet. It is a source-backed staging extract, not a verified master administrative boundary dataset.

## Source and limitations

The County Government of Bomet webpage groups the 25 wards under five headings: Bomet Central, Bomet East, Chepalungu, Konoin and Sotik. The same page reports 66 locations, 177 sub-locations and 1,977 villages. The County Assembly-hosted CIDP copy reports 72 locations, 182 sub-locations and 2,027 villages. Those counts conflict and remain unresolved. See SRC-013 and SRC-014.

The county webpage labels the five headings “Sub-Counties (Constituencies)”. This staging file preserves that source terminology as a combined group label; it does not assert that the county's group is interchangeable with the national-government administrative sub-county. Electoral ward names and boundaries must be checked against the current IEBC Gazette and official boundary sources.

## What is captured

- Five source headings and the 25 ward names listed under them.
- Exact source spelling, including source variants such as “Kippreres”.
- Source references and the reported aggregate figures, with conflicting observations preserved.

## What is not captured

- No village names, village IDs or village counts as records.
- No locations or sub-locations.
- No boundaries, centroids, geometry or household coordinates.
- No official ward codes or legal effective dates.
- No claim that the five group headings are the national-government sub-county hierarchy.

The data can be used to organise source acquisition and cross-checks. It must not be published as a verified administrative register until the current legal and electoral sources have been reconciled.

## Cross-check against later county documents

The FY 2025/2026 County Annual Development Plan and Bomet County Spatial Plan add independent ward-name observations. They show spelling or name-order differences in several entries, including Kongasi/Kongasis, Nyangores/Nyongores, Singoroi/Siongiroi, Ndani/Ndanai, Manaret/Rongena and Cheson/Chesoen.

These are recorded in `ward_name_variants` with source references. Anwani does not decide that they are aliases or silently select one spelling. The legal name and any alias relationship must be checked against the current IEBC gazette and county legal records.

## Per-sub-county aggregate counts: three different source observations

The source review now captures the full reported table breakdowns rather than only countywide totals:

| Source | Bomet Central | Bomet East | Chepalungu | Sotik | Konoin | County total |
|---|---:|---:|---:|---:|---:|---:|
| FY 2020/21 ADP, attributed to County Commissioner | 294 | 320 | 465 | 471 | 427 | 1,977 |
| FY 2023/24 ADP, attributed to County Governor's Office | 180 | 205 | 265 | 325 | 300 | 1,275 |
| CIDP 2023–27 Assembly copy, table cites KNBS 2019 | 294 | 320 | 465 | 501 | 447 | 2,027 |

These are **reported counts**, not lists of village identities. The 1,275 table is attributed to a different office than the 1,977 table. The 2,027 table comes from an Assembly-hosted copy with a cover date of 23 September 2022; its approval/final status is not established. The approved County Government CIDP has a cover date of 1 March 2023 and reports 1,275. This is a version-control issue as well as a source-definition issue. The 1,977 and 2,027 breakdowns share identical counts for Bomet Central, Bomet East and Chepalungu; the difference is in Sotik (+30) and Konoin (+20) in the latter. This pattern is a useful reconciliation lead, not proof of a simple update.

Location and sub-location totals also vary between tables. Anwani keeps every observation with its source attribution and does not add, subtract, or reconcile them automatically.

## CIDP version control finding

The Assembly-hosted CIDP PDF reporting 2,027 villages has a cover date of **23 September 2022**. Its approval/final status has not been established. The approved County Government CIDP hosted by the county and mirrored by the Council of Governors has a cover date of **1 March 2023** and reports **1,275 villages**, with the same 180/205/265/325/300 distribution shown in the approved plan's Table 1-2.

This means the 2,027 figure must not be presented as the approved 2023–2027 CIDP total. It is retained as an earlier Assembly-hosted document observation pending confirmation of its formal status and underlying source. The approved CIDP's Table 1-1 separately attributes the location/sub-location table to the County Commissioner’s Office and Table 1-2 attributes the county-government village distribution to the County Governor’s Office. The different attribution and classification context are important evidence; they still do not prove how either list maps to the national-government administrative village register.

## County sub-ward sources and legal-status assessment

The 2014 Bomet County Coordination of Government Functions Act is listed in the County Assembly repository (SRC-023), but the complete operative text and schedules have not yet been extracted. The County Assembly Bills collection lists a 2019 Amendment Bill (SRC-024). The committee report says it received First Reading on 23 April 2019 (SRC-025); it describes proposals to replace some administrative units with sub-wards, while the committee raises concerns about treating national sub-locations as the boundary basis and recommends a different approach. The report's recommendations are not enacted law. No assent and Gazette publication evidence for an enacted amendment has been established in this review.

The October 2021 Public Service Board appendix is headed **List of Sub Wards** (SRC-026), while the September 2021 recruitment notice lists 14 sub-ward administrator areas with sub-location references (SRC-027). These are valuable operational sources, but they do not prove that sub-wards are villages or that every sub-ward equals a national-government sub-location. The October appendix prints a total of 80; continuation rows have blank parent cells and a count/layout ambiguity. Therefore, no permanent Anwani IDs or canonical village records have been created from these names.

See `data/staging/bomet-subward-source-assessment.json` for the findings and outstanding evidence requirements.

## Complete 2021 sub-ward name transcription

The original Public Service Board PDF has now been inspected across pages 10–11. It explicitly advertises 80 Sub-Ward Administrator posts and its appendix lists 80 named entries. Anwani has transcribed those names into `data/staging/bomet-subward-candidates-2021.json` as historical source candidates, not verified village records. The table has 44 entries on page 10 and 36 on page 11. The three continuation entries at the top of page 11 (KAMUNG’EI, KAMBIRA and SIROIN) continue the KAPLETUNDO ward list from page 10. The source's sub-county spelling `KOINON` is retained verbatim; no canonical county relationship is assigned automatically. Every candidate has no permanent Anwani ID, no boundary geometry and no asserted legal status. The printed 80-post total now reconciles to the transcription, but the authoritative administrative register and legal boundary schedule remain outstanding.

The 2014 Act's legal status is better established: the County Assembly committee report says it was assented to and commenced on 21 July 2014, and describes county zones, areas and villages. The County Government's official administrative-units page also says the Act established sub-county, ward, community and village administration, while locations and sub-locations are national-government units. The complete Act and schedules must still be extracted before detailed legal relationships or boundaries are asserted.

## Newer sub-ward staffing snapshots: 2025 and 2026

Two newer official county recruitment notices change the interpretation of the 2021 list. The April 2025 notice advertises 177 Sub-Ward Administrator Assistant III positions and its schedule labels the geographic column `Sub Location` (SRC-028). The April 2026 notice advertises 182 positions and explicitly labels its columns `Sub County`, `Ward` and `Sub Location` (SRC-029). These notices demonstrate that the county's sub-ward administrative staffing is now being scheduled against named national sub-location references. They do **not** establish that county sub-wards and national-government sub-locations are legally identical or have identical boundaries. The counts and names differ across the 2021, 2025 and 2026 snapshots; Anwani will preserve each dated schedule separately and request the authoritative county crosswalk and boundary register rather than overwriting the national administrative dataset.

## 2026 official sub-ward staffing schedule — 182 rows

The County Government's 2 April 2026 vacancy PDF contains a detailed table for 182 Sub-Ward Administrator Assistant III positions on PDF pages 25–28. Anw ani has transcribed all 182 numbered rows into `data/staging/bomet-subward-candidates-2026.json`. Each record retains the item number, raw sub-county/ward/sub-location labels and PDF page. Crucially, where the source's continued tables leave parent cells blank, the dataset records a null parent and an unresolved relationship rather than guessing. The table is an official operational staffing schedule, not a legal boundary register. It does not prove that county sub-wards and national-government sub-locations are identical geographic units.

## 2025 source-version discrepancy: 177 versus 180

A second official County Government of Bomet-hosted 2025 document has been located: the 17 April 2025 declared vacancies PDF advertises 180 Sub-Ward Administrator Assistant III positions and its detailed schedule enumerates 180 rows (SRC-030). This differs from the separate official county-hosted job-indent PDF registered as SRC-028, which advertises 177 positions. Both source records are retained separately. We have not established whether one superseded the other, whether their scopes differ, or whether the additional rows represent geographic changes. Neither recruitment schedule is treated as the legal boundary register. The 2026 schedule is a later separate snapshot, not proof of which 2025 version was authoritative.

## 8 April 2026 addendum — four additional staffing areas

The County Government's official careers archive lists an addendum dated 8 April 2026. It expressly advertises four additional Sub-Ward Administrator Assistant III posts and names: Chepalungu / Siongiroi / Siongiroi; Sotik / Kapletundo / Lelechwet; Konoin / Kimulot / Mugenyi; and Bomet East / Kembu / Mogoma (SRC-031). These are stored separately in `data/staging/bomet-subward-candidates-2026-addendum.json`, not folded into the 2 April base schedule. If additive as stated, the two notices represent 186 recruitment posts (182 + 4). The four rows remain staffing-area references, not proof of a legal sub-ward register or boundary geometry. The addendum's source page is available in the official county careers archive.

### Clarification of the 2025/2026 recruitment sequence

A source-type review distinguishes the two 2025 files: SRC-028 is a County-hosted Job Indent/staffing-planning document listing 177 areas; SRC-030 is the published declared-vacancies advertisement listing 180 posts. They should not be represented as competing final legal registers. The 2 April 2026 public recruitment advertisement (SRC-029) explicitly states in its closing section that it supersedes the earlier advertisement issued 17 April 2025. The separate Job Indent remains historical planning evidence. The 8 April 2026 addendum (SRC-031) subsequently advertises four additional posts. The recruitment sequence is therefore 182 base posts plus four explicitly additional posts (186 in the recruitment plan), without implying 186 legally established sub-ward boundaries.
