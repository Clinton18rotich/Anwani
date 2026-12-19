# Administrative Geography Crosswalk — Data Model

**Status:** Architecture specification; no cross-system equivalence is asserted.  
**Pilot:** Bomet County (KG-CTY-0036)

## Purpose

The crosswalk connects records from different administrative and statistical systems without collapsing them into one hierarchy. A matching name is a discovery hint, never proof that two units are the same place or share a boundary.

## Separate entity namespaces

Every source record must carry an explicit classification and source-system namespace:

- `national_admin_county`, `national_admin_sub_county`, `national_admin_location`, `national_admin_sub_location`, `national_admin_village`
- `county_admin_county`, `county_admin_sub_county`, `county_admin_ward`, `county_admin_village_unit`, `county_admin_zone`, `county_admin_area`
- `locally_recognised_settlement`
- `census_enumeration_area`, `census_village_reference`
- `electoral_constituency`, `electoral_ward`
- `operational_staffing_area_reference`

These are not interchangeable. In particular, a county sub-ward staffing reference is not automatically a national sub-location, county village unit, or village.

## Crosswalk relationship record

A relationship is a separately sourced assertion, not a foreign-key shortcut. Each candidate relationship must include:

- `relationship_id`: immutable opaque identifier.
- `from_record_ref` and `to_record_ref`: identifiers in their respective source namespaces.
- `relationship_type`: one of `same_entity`, `contains`, `part_of`, `overlaps`, `adjacent_to`, `historical_successor_of`, `historical_predecessor_of`, `name_variant_of`, `staffing_serves`, `unresolved_candidate`.
- `assertion_status`: `candidate`, `corroborated`, `authoritatively_confirmed`, `disputed`, `rejected`, or `superseded`.
- `valid_time`: effective start/end dates, independently of when Anwani learned the fact.
- `recorded_at`: ingestion timestamp.
- `evidence_refs`: one or more registered source IDs and precise page/item/notice references.
- `method`: documentary, spatial, field, community, or authoritative-register comparison.
- `review`: reviewer role, decision, and review date; private reviewer identity is kept outside public data.
- `geometry_relation`: none, exact, contains, overlap, or unknown, with geometry source/version when applicable.

A relationship may not be promoted to `authoritatively_confirmed` without evidence from the competent custodian or legally effective instrument. Spatial similarity alone cannot establish legal identity.

## Name and alias handling

Keep source strings verbatim in source observations. Normalised search keys may be generated separately, but must never overwrite the source spelling. Alias records require their own evidence, validity dates, language/script where known, and review status. Similar names must not be merged automatically.

## Geometry and temporal rules

- Store geometry only when a source supplies it or a documented field-survey process captures it.
- Preserve source CRS, precision, capture/effective dates, generalisation, licence and geometry hash.
- Never derive legal boundaries from a recruitment schedule, aggregate count, ward name, census EA, centroid or device GPS point.
- Boundary changes create new versioned geometry and temporal relationships; they do not rewrite historical facts.
- A staffing-area schedule describes an operational assignment at a date, not necessarily a legal polygon.

## Privacy and publication

Public crosswalks must exclude private verifier details, personal phone numbers, identity documents, household-level census information, precise private homestead coordinates and non-public access instructions. Access to sensitive source evidence is purpose-limited and audited.

## Bomet initial position

The Bomet source set currently contains aggregate counts, ward/group name observations and dated sub-ward staffing-area references. These are useful for discovery and reconciliation, but are not sufficient to assert village identities, official sub-location equivalence, or boundary relationships. The initial crosswalk therefore intentionally has zero confirmed inter-system relationships.

## Promotion workflow

1. Ingest source exactly as published and register source provenance/licensing.
2. Resolve source document version, effective date, custodian and classification.
3. Generate possible matches without merging records.
4. Compare official identifiers and parent references; use spatial comparison only where permitted, versioned geometry exists.
5. Obtain confirmation from the competent national/county custodian or legally effective instrument.
6. Record independent review, disputes and effective dates.
7. Publish only fields permitted by source terms and privacy policy.

## Acceptance criteria

- No record exists without a source namespace and provenance.
- No relationship is inferred from name equality alone.
- No staffing-area reference is silently promoted to an administrative unit.
- No relationship loses its valid-time interval or source evidence.
- Disputed and superseded assertions remain queryable historically.
- A user can inspect why two records are linked and who/what authority supports that link.

## Evidence and decision ledger

Reviewer decisions are represented as append-only events in the separate evidence and decision ledger specification. Each event preserves source-scoped record references, precise evidence locations, reviewer role, explanation, valid time and recorded time. An authoritative confirmation requires a documented competent-authority basis; a role label alone is not proof of authority.

The current Python ledger is an in-memory domain/test adapter only. It is not durable storage, does not authenticate reviewers and does not promote any relationship into this crosswalk. Production persistence and reviewer governance remain explicit acceptance gates. See `docs/architecture/crosswalk-evidence-decision-ledger.md`.
