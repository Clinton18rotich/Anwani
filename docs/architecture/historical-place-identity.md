# Historical Place Identity and Address Resolution

**Status:** Binding data-model specification; no historical place-change events have been loaded.

## 1. Purpose

Anwani addresses must remain resolvable when a village, settlement or administrative unit is renamed, divided, merged, transferred, abolished or reclassified. The registry must preserve what was true at a historical date and what is believed or officially known today.

## 2. Stable identity is not a name

- Every Anwani place receives an opaque, permanent `ANW-...` identifier.
- Names, spellings, aliases, language forms and administrative labels are versioned attributes, never primary keys.
- A source identifier remains inside its source namespace and is never silently reused as an Anwani ID.
- A name match alone never proves two records are the same place.
- A boundary change does not automatically mean a new identity; a split, merger or materially different settlement may require new identities and explicit relationships.
- Never recycle an ID after retirement.

## 3. Two clocks: valid time and recorded time

Every historical assertion has two independent time dimensions:

1. **Valid time:** when the event or relationship was true in the real world or under the relevant legal instrument (`valid_from`, optional `valid_to`).
2. **Recorded time:** when Anwani captured the assertion (`recorded_at`).

This allows the registry to answer both: “What was the official name on 1 January 2010?” and “What did Anwani know on 1 January 2010?” A late-arriving Gazette notice must not rewrite the fact that Anwani learned of it later.

## 4. Event types

| Event | Meaning | Identity handling |
|---|---|---|
| `renamed` | Same evidenced place receives a different name | Retain ID only when continuity is supported; preserve old name and dates |
| `split` | One place is divided into distinct successor places | Retain predecessor; assign new successor IDs; link all |
| `merged` | Two or more places become one successor | Retain predecessors; assign successor ID; link all |
| `abolished` | Official unit ceases to exist | Retire classification/validity, never delete history |
| `transferred` | Unit's administrative parent changes | Preserve place ID if identity is continuous; version parent relationship |
| `boundary_adjusted` | Boundary changes | Version geometry; retain identity only where continuity is supported |
| `administrative_reclassified` | Same geography is classified differently by a competent system | Keep source-system namespace and classification history distinct |
| `identity_confirmed` | Evidence resolves an earlier identity candidate | Record the decision and evidence; never erase rejected candidates |

A place can have several independent classifications at once (for example, a national-government village, a county village unit and a locally recognised settlement). Their histories must not be collapsed into one event stream.

## 5. Historical relationships

Use explicit, evidence-backed relationships such as `historical_predecessor_of`, `historical_successor_of`, `renamed_to`, `split_into`, `merged_into`, `administrative_parent_changed_to` and `boundary_version_succeeded_by`. Relationships have their own IDs, evidence, status and valid-time interval. Do not infer them from similar names, centroids, ward membership or census EA similarity.

## 6. Evidence and verification

Every event requires one or more registered source references and a precise source location (page, Gazette notice, clause, register row or field-verification record) in its relationship note or linked evidence record. Keep original source text verbatim. Distinguish:

- `candidate`: a possible event requiring review;
- `corroborated`: supported by multiple independent sources but not yet confirmed by the competent authority;
- `authoritatively_confirmed`: supported by the competent custodian or legally effective instrument;
- `disputed`: credible evidence conflicts;
- `rejected`: reviewed and not accepted;
- `superseded`: replaced by a later assertion without deleting the earlier one.

Community testimony is valuable evidence of local use and identity, but cannot by itself amend a Gazette notice or county law. A historical name or successor claim must never be presented as official without the appropriate evidence.

## 7. API behaviour

The future API should support:
- current record by permanent Anwani ID;
- historical record as at a specified date;
- event timeline for a place;
- old-name/alias search with source and validity context;
- predecessor/successor navigation;
- `known_as_of` queries that constrain recorded time;
- status and confidence/provenance display;
- ambiguity responses when several candidates remain.

A historical lookup must return the source classification and date basis. It must not silently route a delivery to a successor location: the user must confirm the current destination, and Chukua must independently validate operational reachability.

## 8. Ingestion and promotion safeguards

1. Ingest source documents and registers into immutable source snapshots with checksums and licence metadata.
2. Extract candidate events without mutating master place records.
3. Validate event structure, dates, source references and event-specific predecessor/successor counts.
4. Review names, identifiers, legal instruments and geometry separately.
5. Obtain competent-authority confirmation for official administrative claims.
6. Promote the event with reviewer role and timestamp; retain rejected/disputed candidates.
7. Publish only fields permitted by source licence and privacy rules.

No historical events are currently loaded. The model is prepared, not a claim that Anwani has a complete historical gazetteer.

## 9. Acceptance criteria

- Permanent place IDs are opaque and never recycled.
- Valid time and recorded time are separate.
- Every event references registered evidence.
- Split/merge/rename/abolition semantics are validated.
- No event is promoted from name similarity alone.
- Rejected and disputed assertions remain auditable.
- No event automatically changes a delivery destination or discloses private coordinates.


## Historical relationship query behaviour

The historical event query layer is implemented in:
- `scripts/historical_relationship_repository_postgres.py`
- `scripts/historical_relationship_service.py`

A caller with `places:history:read` can retrieve events where a place appears as a subject or successor. Queries can be constrained by valid date and by the time Anwani recorded the event. Callers can request only authoritatively confirmed events or include candidate, corroborated, disputed, rejected and superseded records with their status preserved.

The service classifies each relationship relative to the requested place as predecessor, successor or same-identity. It returns related permanent IDs and evidence metadata. It deliberately does **not** choose a current destination or redirect a customer to a successor. Historical relationships are not proof of present-day reachability or delivery suitability; the current destination must be resolved and confirmed independently.

This is a direct event lookup, not yet a recursive multi-generation lineage graph. Recursive traversal must preserve event status, valid-time ordering, cycles, ambiguity and branch splits rather than selecting a single successor automatically.


## Bounded historical lineage graph

A first bounded graph traversal is implemented in `scripts/historical_relationship_service.py`. It follows recorded subject-to-successor relationships across multiple generations, preserving event IDs, evidence references, review status and valid/recorded dates. It retains all branches of a split and reports directed cycles rather than choosing a preferred lineage.

Traversal is bounded by maximum depth, maximum node count and per-place event limit. The response reports truncation explicitly. By default, graph traversal includes only authoritatively confirmed events; callers may explicitly request non-authoritative records for research and review. The graph is a historical evidence structure, not a current address resolver, and never redirects a delivery or selects a successor automatically.

This initial graph is bounded and in-memory assembled from repository queries. It is not yet a materialized national graph, a spatial topology engine or an exhaustive historical reconstruction. Production rollout still requires a real PostgreSQL/PostGIS integration test suite, query-plan review, event-data governance and source licensing approval.
