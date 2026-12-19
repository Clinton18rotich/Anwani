"""Resolve source parent references without collapsing administrative systems."""
from __future__ import annotations
from collections import defaultdict

class ParentResolutionError(ValueError):
    pass

ALLOWED_PARENT_CLASSES = {
    "national_admin_village": {"national_admin_sub_location"},
    "national_admin_sub_location": {"national_admin_location"},
    "national_admin_location": {"national_admin_sub_county"},
    "national_admin_sub_county": {"national_admin_county"},
    "county_admin_village_unit": {"county_admin_ward", "county_admin_sub_county"},
    "county_admin_ward": {"county_admin_sub_county", "county_admin_county"},
    "county_admin_sub_county": {"county_admin_county"},
    "electoral_ward": {"electoral_constituency"},
    "electoral_constituency": {"national_admin_county"},
    "census_enumeration_area": {"national_admin_sub_location"},
    "census_village_reference": {"national_admin_sub_location"},
    "operational_staffing_area_reference": set(),
    "locally_recognised_settlement": set(),
    "national_admin_county": set(),
    "county_admin_county": set(),
    "county_admin_zone": {"county_admin_sub_county", "county_admin_ward"},
    "county_admin_area": {"county_admin_zone", "county_admin_ward"},
}

def resolve_parent_references(records):
    """Resolve explicit parent refs within the same source; never infer identity."""
    if not isinstance(records, list):
        raise ParentResolutionError("records must be a list")
    index, seen = defaultdict(list), set()
    for row in records:
        if not isinstance(row, dict):
            raise ParentResolutionError("each record must be an object")
        source, ref, classification = row.get("source_ref"), row.get("source_record_ref"), row.get("record_classification")
        if not all(isinstance(v, str) and v for v in (source, ref, classification)):
            raise ParentResolutionError("each record requires source_ref, source_record_ref and classification")
        key = (source, ref)
        if key in seen:
            raise ParentResolutionError(f"duplicate source record key: {key}")
        seen.add(key)
        if classification not in ALLOWED_PARENT_CLASSES:
            raise ParentResolutionError(f"unsupported classification: {classification}")
        index[key].append(row)
    results = []
    for child in records:
        refs = child.get("source_parent_refs", [])
        if not isinstance(refs, list) or any(not isinstance(v, str) or not v for v in refs):
            raise ParentResolutionError("source_parent_refs must be an array of non-empty strings")
        if len(set(refs)) != len(refs):
            raise ParentResolutionError("duplicate parent source reference")
        allowed = ALLOWED_PARENT_CLASSES[child["record_classification"]]
        for ref in refs:
            matches = index.get((child["source_ref"], ref), [])
            if not matches:
                status, parent_class = "unresolved_missing_parent", None
            elif len(matches) > 1:
                status, parent_class = "unresolved_ambiguous_parent", None
            else:
                parent_class = matches[0]["record_classification"]
                status = "resolved_source_parent" if parent_class in allowed else "incompatible_parent_classification"
            results.append({
                "child": {"source_ref": child["source_ref"], "source_record_ref": child["source_record_ref"]},
                "parent_source_record_ref": ref, "parent_classification": parent_class,
                "status": status, "allowed_parent_classifications": sorted(allowed),
                "identity_equivalence_asserted": False, "permanent_anwani_id_assigned": False
            })
    return results