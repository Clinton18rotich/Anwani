"""Time-aware checks for explicit source-scoped administrative parent references."""
from __future__ import annotations
from datetime import date
from collections import defaultdict

class TemporalParentError(ValueError):
    pass

def _parse(value, label):
    if value is None:
        return None
    if not isinstance(value, str):
        raise TemporalParentError(f"{label} must be an ISO date or null")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise TemporalParentError(f"{label} must be an ISO date or null") from exc

def _interval(row, label):
    start = _parse(row.get("effective_from"), label + ".effective_from")
    end = _parse(row.get("effective_to"), label + ".effective_to")
    if start and end and end < start:
        raise TemporalParentError(f"{label} effective_to precedes effective_from")
    return start, end

def resolve_temporal_parent_references(records):
    """Check whether explicit parent source-record intervals contain child intervals.

    Null endpoints mean the source does not state a bound, not infinite certainty.
    The function reports unknown/partial temporal evidence rather than filling it.
    """
    if not isinstance(records, list):
        raise TemporalParentError("records must be a list")
    index, seen = defaultdict(list), set()
    for i, row in enumerate(records):
        if not isinstance(row, dict):
            raise TemporalParentError("each record must be an object")
        source, ref = row.get("source_ref"), row.get("source_record_ref")
        if not isinstance(source, str) or not source or not isinstance(ref, str) or not ref:
            raise TemporalParentError("each record requires source_ref and source_record_ref")
        key = (source, ref)
        if key in seen:
            raise TemporalParentError(f"duplicate source record key: {key}")
        seen.add(key)
        index[key].append((row, _interval(row, f"records[{i}]")))
    output = []
    for i, child in enumerate(records):
        child_start, child_end = _interval(child, f"records[{i}]")
        refs = child.get("source_parent_refs", [])
        if not isinstance(refs, list) or any(not isinstance(x, str) or not x for x in refs):
            raise TemporalParentError("source_parent_refs must be an array of non-empty strings")
        if len(set(refs)) != len(refs):
            raise TemporalParentError("duplicate parent source reference")
        for parent_ref in refs:
            matches = index.get((child["source_ref"], parent_ref), [])
            if not matches:
                status, parent = "unresolved_missing_parent", None
            elif len(matches) != 1:
                status, parent = "unresolved_ambiguous_parent", None
            else:
                parent, (parent_start, parent_end) = matches[0]
                if None in (child_start, child_end, parent_start, parent_end):
                    status = "temporal_validity_unknown"
                elif parent_start <= child_start and (parent_end is None or parent_end >= child_end):
                    status = "resolved_temporal_parent"
                elif parent_end is not None and parent_end < child_start:
                    status = "parent_not_valid_at_child_start"
                else:
                    status = "parent_validity_partial_overlap"
            output.append({
                "child": {"source_ref": child["source_ref"], "source_record_ref": child["source_record_ref"]},
                "parent_source_record_ref": parent_ref,
                "parent_effective_from": parent.get("effective_from") if parent else None,
                "parent_effective_to": parent.get("effective_to") if parent else None,
                "child_effective_from": child.get("effective_from"),
                "child_effective_to": child.get("effective_to"),
                "status": status,
                "relationship_asserted": False,
                "permanent_anwani_id_assigned": False,
            })
    return output