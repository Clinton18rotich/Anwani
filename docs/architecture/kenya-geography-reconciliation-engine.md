# Kenya Geography Reconciliation Engine

**Status:** Explainable candidate discovery and ordinal review prioritisation. No equivalences asserted.  
**Pilot:** Bomet County; no national coverage claim.

## Purpose

Compare source observations from KNBS, national administration, county governments, IEBC, Gazette notices, historical registers and community evidence without deciding identity automatically.

## Discovery signals

The engine preserves original source spelling and creates search-only normalised keys from official names and explicitly supplied aliases. A candidate may be surfaced across independent source IDs when names/aliases match exactly after normalisation. Fuzzy matches are not silently accepted.

Each candidate records:
- both source-native record keys and classifications;
- shared normalised name values;
- shared parent source references, explicitly unverified;
- effective-date overlap, non-overlap or incomplete temporal evidence;
- explainable evidence signals;
- an ordinal review tier.

## Review tiers are not confidence scores

- `priority_review`: same classification, shared source-parent reference and overlapping stated validity intervals.
- `standard_review`: same classification plus either shared parent reference or overlapping intervals.
- `cautious_review`: cross-classification, missing or conflicting corroboration, or other weaker discovery conditions.

These tiers only order a human work queue. They are not probabilities, confidence percentages, evidence of legal authority or a recommendation to confirm identity. Missing date bounds are unknown, not infinite. Parent references are source-local strings and do not establish that parent units are the same entity.

## Non-negotiable safeguards

- No name-only identity assignment, automatic merge, relationship assertion or destination redirect.
- Same-source records are not treated as independent corroboration.
- Census enumeration areas, census village references, national administrative villages, county village units, electoral units and operational staffing areas remain distinct.
- Geometry comparison is not performed by this module. A future spatial stage must require licensed versioned geometry, CRS, accuracy, valid dates and method provenance.
- Source authority and licensing must be reviewed independently; no numerical source-authority weights are invented.
- Human decisions are recorded through the separate append-only crosswalk decision ledger and reviewer-authority controls.

## Limitations

The engine is a deterministic candidate generator, not an identity resolver or public API. It does not validate source record existence, authenticate reviewers, inspect Gazette legal effect, or load national data. No national reconciliation decisions or village identities are created by running it.
