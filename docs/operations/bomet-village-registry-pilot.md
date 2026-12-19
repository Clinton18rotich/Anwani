# Bomet County — Village Registry Pilot Source Profile

**Status:** Source-discovery pilot only. No Bomet village identities have been imported or verified.

## Why Bomet is a useful pilot

The County Government of Bomet's own published materials expose a real data-quality problem that Anwani must solve before building addresses. Three official county sources report different counts for locations, sub-locations and villages.

| Source | Locations | Sub-locations | Villages |
|---|---:|---:|---:|
| Bomet CIDP 2023–2027 (Maarifa/CoG copy) | 77 | 190 | 1,275 |
| Bomet CIDP 2023–2027 (County Assembly copy) | 72 | 182 | 2,027 |
| County Government official webpage | 66 | 177 | 1,977 |

All three reviewed sources report five sub-counties and 25 wards. The underlying source dates, definitions and reporting scopes still need written clarification.

Sources:
- SRC-012 — [Bomet CIDP 2023–2027, Maarifa/CoG copy](https://maarifa.cog.go.ke/sites/default/files/2024-06/BOMET%20CIDP-2023-2027.pdf)
- SRC-014 — [Bomet CIDP 2023–2027, County Assembly copy](https://www.bometassembly.go.ke/images/easyblog_articles/105/BOMET-CIDP-2023---2027---28.2.2023_compressed.pdf)
- SRC-013 — [County Government of Bomet administrative units webpage](https://bomet.go.ke/about)

## Interpretation

These differences are not a reason to pick the largest, smallest or newest-looking number. They may reflect:
- Different definitions of village.
- National-government versus county-government classifications.
- Changes in administrative units or reporting dates.
- Different source datasets or compilation methods.
- Errors in one or more documents.

Anwani must obtain the underlying village lists and establish the classification represented by each figure before using them as registry totals.

## Pilot questions for Bomet

1. What is the current official county-government village-unit list, and under which county legislation and amendments was it established?
2. What are the current national-government administrative villages, locations and sub-locations, supported by Gazette notices?
3. Do the county and national-government village classifications refer to the same places? Where they do, what evidence supports the cross-reference?
4. What source and geographic definition produced the 2019 village count?
5. Can Bomet provide village identifiers, parent ward/sub-county relationships, effective dates and GIS boundaries?
6. Which county office and national administration office can validate names and disputed parent relationships?

## Pilot acceptance gate

Do not import a village as verified until the source record, classification, name, parent relationship, effective date and reuse permission are documented. Geometry is a separate verification dimension. A count in a planning document is not a village register.

The machine-readable observations and safeguards are in `data/staging/bomet-village-source-profile.json`.
