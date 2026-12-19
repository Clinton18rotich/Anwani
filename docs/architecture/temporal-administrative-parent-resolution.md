# Temporal Administrative Parent Resolution

**Status:** Time-interval diagnostic over source-native references; not a legal determination.

## Why time matters

Administrative parent relationships can change. A village record may refer to a sub-location that later changes, or a parent unit may be divided. Current parentage must not be projected backwards without evidence.

## Behaviour

The resolver checks explicit parent references within the same source namespace and compares the stated effective intervals of child and parent records. It reports a parent as temporally resolved only when the parent interval fully covers the child's stated interval. Missing dates produce `temporal_validity_unknown`; partial overlap and expired-parent cases remain unresolved.

## Important constraints

- Null dates mean the source has not supplied a bound; they do not mean the relationship is timeless.
- Source record references identify exact source observations. This foundation rejects duplicate source keys; distinct historical versions need distinct source record references.
- It does not infer parent relationships from names, coordinates, current administrative structure or other sources.
- It does not determine whether a Gazette notice is legally effective. Reviewers must verify authority, publication, commencement and amendments.
- It does not create an Anwani identity, merge places, redirect old addresses or publish a crosswalk.

## Next stage

Build an evidence-backed reviewer decision ledger with immutable decisions, source citations, reviewer authority, valid-time and recorded-time fields. Only accepted decisions may be used to publish a versioned cross-source administrative crosswalk.