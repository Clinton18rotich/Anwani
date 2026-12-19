# Administrative Parent Resolution

**Status:** Source-reference resolver foundation; no national hierarchy or cross-system equivalence is asserted.

## Purpose

Source records sometimes contain explicit parent references. This resolver checks whether a referenced parent record exists in the same registered source namespace and whether its classification is an allowed direct parent class. It does not infer absent parent links or match names across sources.

## Resolution rules

- Parent references are source-native identifiers, scoped by source_ref.
- A parent in another source is not substituted, even if its name or identifier looks similar.
- Missing references remain unresolved; multiple matches are ambiguous; incompatible parent classes are flagged.
- Allowed class relationships are conservative guardrails for review, not legal determinations.
- Census enumeration areas may reference a sub-location as a statistical parent, but this does not make the EA a village.
- Operational staffing references and locally recognised settlements have no assumed administrative parent hierarchy.
- County and national-government administrative systems remain distinct.
- Constituency and ward relationships are kept in the electoral namespace; a constituency's county association requires separate evidence.

## Output and limitations

The resolver returns source keys, parent classification, resolution status and allowed classes. It never assigns Anwani IDs, asserts equivalence, creates geometry, or writes crosswalk relationships. It is an in-memory diagnostic over supplied records; no persistent reviewer decision store or API is included.

## Next steps

A later reviewer workflow must capture evidence, reviewer role, decision, valid-time interval and recorded-time interval. Only then may an approved crosswalk expose parent relationships across source systems. Production spatial hierarchy work additionally requires licensed versioned geometries and authoritative boundary evidence.