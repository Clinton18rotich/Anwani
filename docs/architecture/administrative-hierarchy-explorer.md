# Administrative Geography Hierarchy Explorer

**Status:** Read-only domain foundation; not a deployed API or populated national hierarchy.

## Purpose

The explorer renders parent-child relationships explicitly stated inside one source register and namespace. It supports national administration, county-government administration, census cartography, electoral records and other namespaces as separate views.

## Parentage rules

A child is connected to a parent only when its `source_parent_refs` names that parent's `source_record_ref` in the same `source_ref`. The existing administrative parent resolver checks that the parent classification is permitted for the child classification. Names, coordinates, matching ward labels and cross-source assumptions are never used to create parentage.

A record may have multiple explicit parents where the source register records them. This is represented as a graph, not silently forced into a single-parent tree. Cycles are rejected. Missing and incompatible parent references remain visible as unresolved evidence.

## Temporal exploration

`as_of_date` filters records by their source effective interval. Unknown interval endpoints remain unknown; the explorer does not invent dates. Parent references to records outside the selected time window are not silently connected.

## Namespace separation

The caller must choose both a source reference and namespace. A census enumeration area is explored in its census namespace and is not converted into a village. County village units, national administrative villages, electoral wards and operational staffing references remain distinct.

## Output

The response contains roots, recursively nested children, source names and IDs, source classification/status, effective dates, parent references, unresolved references and explicit no-inference flags. A requested root is an exact source record reference, not a name search.

## Current limitations

- This is a pure Python domain component, not a web endpoint or map UI.
- The current national gazetteer staging registry has zero source records.
- The hierarchy can only show parent links supplied in source records.
- It does not create crosswalk equivalences or permanent Anwani place IDs.
- It does not establish legal validity or national completeness.
- Multi-parent graphs can appear under more than one branch; consumers should de-duplicate by source-scoped record key when traversing.

## Production requirements

Before deployment, add authenticated API routes, permission and licence filtering, database-backed source-record storage, indexed parent lookups, bounded pagination/depth, audit logging, response schemas and contract tests. Do not expose restricted evidence or personal census data.
