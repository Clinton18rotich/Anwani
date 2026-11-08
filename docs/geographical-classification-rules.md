# KenyaGeo — Geographical Classification Rules

Version: 1.0
Status: Foundational specification

## 1. Purpose

KenyaGeo maintains separate, evidence-based geographical
classifications for Kenya.

The database must not combine different administrative systems
merely because they share names or similar geographical labels.

## 2. Master county register

The 47 constitutionally established counties form the common
reference register.

Every geographical record must reference a valid county ID.

County names and identifiers must be consistent across all
three classification systems.

Primary authority:
Constitution of Kenya, 2010, Article 6 and First Schedule.

## 3. Electoral classification

Hierarchy:

County
  └── Constituency
        └── Electoral Ward

Rules:
- Constituencies must be supported by official electoral records.
- Wards must be supported by official electoral records.
- Official electoral codes must be preserved.
- Boundary changes and electoral reviews must be versioned.
- Names alone are not sufficient evidence of geographical identity.

Primary authority:
Constitution of Kenya, Article 89.
IEBC official electoral records and Gazette notices.

## 4. National government administration

Working hierarchy:

County
  └── National Administrative Sub-county
        └── Division
              └── Location
                    └── Sub-location
                          └── Village

Rules:
- These units must be supported by national government records.
- Gazette notices must be recorded individually.
- Establishment, renaming, subdivision and abolition must be tracked.
- Historical units must not silently overwrite current records.
- Missing parent relationships must remain unresolved until verified.
- Village records must not be invented or inferred.

Primary authority:
Ministry of Interior records and Kenya Gazette notices.

## 5. County government classification

Working hierarchy:

County
  └── County Government Sub-county
        └── County Ward
              └── County Village Unit

Legal rules:
- County-government sub-counties are equivalent to constituencies
  under Section 48(1)(b) of the County Governments Act.
- County wards are the wards established under Article 89 and
  Section 26 of the Act.
- County assemblies determine the number of village units.
- County assemblies must enact legislation establishing and
  delineating village units.
- Section 48(2) provides special treatment for constituencies
  or parts of constituencies falling within urban areas or cities.
- County-specific village units require county-specific evidence.

Primary authority:
County Governments Act, 2012, Section 48.

## 6. Relationships between classifications

Relationships must be explicit records.

Examples:
- County-government sub-county to electoral constituency:
  statutory equivalence under Section 48(1)(b).
- County-government ward to electoral ward:
  statutory relationship under Section 48(1)(c).
- National administrative sub-county to constituency:
  requires independent geographical evidence.
- National location to electoral ward:
  requires verified geographical evidence.

Do not assume that national administrative boundaries and
electoral boundaries are identical.

## 7. Identity and identifiers

Every record must have:
- A stable KenyaGeo internal ID.
- An official code where one exists.
- An official name.
- A classification system.
- A county reference.
- A verification status.
- A source reference.
- Effective dates where established.

Internal IDs must never depend on names alone.

## 8. Verification statuses

verified:
Supported by authoritative evidence.

provisional:
A credible record exists, but evidence is incomplete.

disputed:
Sources conflict or geographical identity is uncertain.

No disputed or provisional record may silently become verified.

## 9. Historical records

Do not delete historical geographical identities.

Record:
- Establishment date.
- Effective date.
- Renaming date.
- Abolition or replacement date.
- Previous and successor relationships.
- Supporting source.

Unknown dates must remain null.

## 10. Population statistics

Population is a statistical attribute, not a geographical identity.

Every population figure must carry:
- Reference year.
- Statistical source.
- Geographic unit.
- Source publication.
- Licensing status.

Census population must not be presented as current population.

## 11. Commercial and licensing controls

Before incorporating third-party information into a commercial
release, verify its reuse and redistribution permissions.

KenyaGeo must distinguish:
- Public legal facts.
- Government-published datasets.
- Third-party licensed datasets.
- KenyaGeo-created identifiers and software.
- KenyaGeo verification and value-added services.

Do not claim exclusive ownership of public geographical facts.

## 12. Data acceptance rule

A geographical record may enter the verified production dataset
only when its identity, classification, parent relationship and
source evidence have been reviewed.

No invented records.
No unsupported parent relationships.
No automatic name-based cross-system merging.
