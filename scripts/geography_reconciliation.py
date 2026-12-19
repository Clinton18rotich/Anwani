"""Conservative candidate discovery across Kenya's geographic source namespaces."""
from __future__ import annotations
import re
import unicodedata
from itertools import combinations

class ReconciliationError(ValueError):
    pass

def normalise_discovery_name(value: str) -> str:
    """Return a search-only key; never overwrite source spelling."""
    if not isinstance(value, str) or not value.strip():
        raise ReconciliationError("source_name must be a non-empty string")
    value = unicodedata.normalize("NFKC", value).casefold().strip()
    value = "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))
    value = re.sub(r"[^\\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())

def generate_candidates(records):
    """Return explainable review candidates; never assert equivalence."""
    if not isinstance(records, list):
        raise ReconciliationError("records must be a list")
    keyed, seen = [], set()
    for record in records:
        if not isinstance(record, dict):
            raise ReconciliationError("each record must be an object")
        key = (record.get("source_ref"), record.get("source_record_ref"))
        if not all(key):
            raise ReconciliationError("each record requires source_ref and source_record_ref")
        if key in seen:
            raise ReconciliationError(f"duplicate source record key: {key}")
        seen.add(key)
        name = normalise_discovery_name(record.get("source_name"))
        if not record.get("record_classification") or not record.get("source_namespace"):
            raise ReconciliationError("each record requires classification and namespace")
        keyed.append((key, record, name))

    candidates = []
    for left, right in combinations(keyed, 2):
        left_key, a, a_name = left
        right_key, b, b_name = right
        if left_key[0] == right_key[0] or a_name != b_name:
            continue
        same_class = a["record_classification"] == b["record_classification"]
        same_namespace = a["source_namespace"] == b["source_namespace"]
        shared_parent = bool(set(a.get("source_parent_refs", [])) & set(b.get("source_parent_refs", [])))
        if same_class and same_namespace:
            continue
        if same_class and shared_parent:
            strength, reasons = "strong_review_candidate", ["exact_normalised_name", "same_record_classification", "shared_source_parent_reference"]
        elif same_class:
            strength, reasons = "review_candidate", ["exact_normalised_name", "same_record_classification"]
        else:
            strength, reasons = "cross_classification_name_collision", ["exact_normalised_name", "different_record_classifications"]
        candidates.append({
            "left": {"source_ref": left_key[0], "source_record_ref": left_key[1]},
            "right": {"source_ref": right_key[0], "source_record_ref": right_key[1]},
            "discovery_strength": strength, "reasons": reasons,
            "left_classification": a["record_classification"],
            "right_classification": b["record_classification"],
            "left_namespace": a["source_namespace"], "right_namespace": b["source_namespace"],
            "decision": "human_review_required", "relationship_asserted": False,
            "permanent_anwani_id_assigned": False,
            "warning": "Name similarity is discovery only. Verify source identity, parent units, dates, legal classification and evidence."
        })
    return candidates
