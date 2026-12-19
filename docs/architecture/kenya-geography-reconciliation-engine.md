# Kenya Geography Reconciliation Engine

**Status:** Candidate-discovery foundation; no equivalences asserted.  
**Pilot:** Bomet County; no national coverage claim.

## Purpose

The engine compares source observations from KNBS, national administration, county governments, IEBC, Gazette notices, historical registers and community evidence. It is not an automated authority for deciding that two names or administrative units are the same.

## Processing stages

1. Preserve each source record verbatim in its own namespace.
2. Validate source identity, classification, effective dates, evidence location, privacy and licence.
3. Generate deterministic discovery candidates from exact normalised-name matches across independent sources.
4. Explain why each pair was surfaced, including classification differences and available parent-reference clues.
5. Route candidates to a reviewer with original evidence and unresolved questions.
6. Record an independently reviewed crosswalk assertion only after competent-authority evidence and temporal checks.
7. Publish only fields allowed by source terms and privacy policy.

## Candidate rules

- Normalisation is a separate search key; it never overwrites source spelling.
- Fuzzy and partial matches are not automatically promoted.
- Same-name records in different classifications are surfaced as name collisions, not equivalences.
- Same-class records with matching names and source-parent references are stronger review candidates, not confirmed matches.
- Parent references are compared as source strings only; they are not treated as common identities without independent review.
- A record from one source is not compared with another row from that same source as independent corroboration.
- Every candidate remains human-review-required. The engine cannot assign permanent Anwani IDs or write crosswalk relationships.

## Required human review

Reviewers examine source authority and version, exact page/notice/row, legal classification, parent administrative unit, effective dates, amendments, spelling and language variants, boundary evidence, licensing, privacy and conflicting evidence. A name match or spatial overlap alone is insufficient.

## Administrative namespaces

National administrative counties/sub-counties/locations/sub-locations/villages; county administrative counties/sub-counties/wards/village units/zones/areas; census village references and enumeration areas; electoral constituencies and wards; locally recognised settlements; and operational staffing areas remain distinct.

Census enumeration areas are statistical collection geographies and must not be assumed to be villages. Staffing areas are operational references, not proof of legal administrative units. County village units and national-government villages remain separate unless an authoritative instrument establishes a specific relationship.

## Bomet pilot

Existing Bomet staging material contains conflicting aggregate village counts, spelling variants and staffing-area observations. The engine must not manufacture village identities from aggregates or infer boundaries from recruitment schedules. No source request has been sent to KNBS or county offices; no restricted census data is imported.

## Output contract

A candidate includes both source keys, original classifications and namespaces, discovery strength, explicit reasons, a human-review requirement, and negative flags confirming that no relationship or permanent ID was assigned. Candidate output is a work queue, not a public geography API.

## Safeguards and future work

Results are deterministic; duplicate source keys are rejected; input source records are not mutated; no external network access, automatic promotion, merging, redirection or deletion occurs. Next steps are an immutable reviewer workflow and temporal parent-unit resolver. Spatial comparison must wait for licensed, versioned geometries with CRS and accuracy metadata. No production PostGIS connection or public reconciliation endpoint is enabled.
