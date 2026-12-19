# Historical administrative timeline read model

`scripts/administrative_timeline.py` builds a read-only timeline for one
permanent Anwani place ID from separately supplied, already retrieved records:
historical identity events, spatial boundary observations, place-record
versions and explicit administrative classification assertions.

## Separate evidence streams

Each item retains its own kind and provenance. A spatial comparison is never
converted into a legal boundary event. A place-record version is not an
administrative reclassification unless an explicit reviewed assertion says so.
Source-level administrative observations without an approved crosswalk to a
permanent Anwani ID are deliberately not joined into a place timeline.

Namespaces remain distinct: national administrative, county administrative,
locally recognised, census enumeration area, electoral and operational
staffing. A census enumeration area may cover a village, several villages or
part of a village; this read model never labels an EA as a village.

## Time and review

The read model supports a valid-date cutoff and a recorded-time cutoff. By
default it includes only authoritatively confirmed historical identity events.
Research callers may explicitly include candidate, corroborated, disputed,
rejected and superseded events; status remains visible. Spatial observations
and classification assertions are labelled as such and are not presented as
official legal conclusions.

This is a projection function, not yet a public API endpoint or a database
materialized view. Callers must perform authentication, privacy filtering,
source licensing checks and repository retrieval before invoking it. It does
not infer identities, cross-source equivalence, village status, legal effect,
or delivery destination.
