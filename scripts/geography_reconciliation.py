"""Explainable, conservative discovery and ranking of cross-source place candidates.

Ranking is a work-queue aid, not a probability, identity decision, or authority score.
"""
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
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def _names(record):
    values = [record.get("source_name")]
    aliases = record.get("source_aliases", [])
    if not isinstance(aliases, list) or any(not isinstance(v, str) or not v.strip() for v in aliases):
        raise ReconciliationError("source_aliases must be an array of non-empty strings")
    values.extend(aliases)
    return {normalise_discovery_name(v) for v in values}


def _date(value, field):
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", value):
        raise ReconciliationError(f"{field} must use YYYY-MM-DD or be null")
    from datetime import date
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ReconciliationError(f"{field} must be an ISO date or null") from exc


def _temporal_signal(a, b):
    a0, a1 = _date(a.get("effective_from"), "effective_from"), _date(a.get("effective_to"), "effective_to")
    b0, b1 = _date(b.get("effective_from"), "effective_from"), _date(b.get("effective_to"), "effective_to")
    if a0 and a1 and a1 < a0 or b0 and b1 and b1 < b0:
        raise ReconciliationError("effective_to precedes effective_from")
    if None in (a0, a1, b0, b1):
        return "temporal_evidence_incomplete"
    if a1 < b0 or b1 < a0:
        return "non_overlapping_validity_periods"
    return "overlapping_validity_periods"


def _record_key(record):
    return {"source_ref": record["source_ref"], "source_record_ref": record["source_record_ref"]}


def generate_candidates(records):
    """Return explainable review candidates; never assert equivalence."""
    if not isinstance(records, list):
        raise ReconciliationError("records must be a list")
    keyed, seen = [], set()
    for record in records:
        if not isinstance(record, dict):
            raise ReconciliationError("each record must be an object")
        key = (record.get("source_ref"), record.get("source_record_ref"))
        if not all(isinstance(v, str) and v for v in key):
            raise ReconciliationError("each record requires source_ref and source_record_ref")
        if key in seen:
            raise ReconciliationError(f"duplicate source record key: {key}")
        seen.add(key)
        if not isinstance(record.get("record_classification"), str) or not record["record_classification"]:
            raise ReconciliationError("each record requires classification")
        if not isinstance(record.get("source_namespace"), str) or not record["source_namespace"]:
            raise ReconciliationError("each record requires namespace")
        parents = record.get("source_parent_refs", [])
        if not isinstance(parents, list) or any(not isinstance(v, str) or not v for v in parents):
            raise ReconciliationError("source_parent_refs must be an array of non-empty strings")
        valid_from = _date(record.get("effective_from"), "effective_from")
        valid_to = _date(record.get("effective_to"), "effective_to")
        if valid_from and valid_to and valid_to < valid_from:
            raise ReconciliationError("effective_to precedes effective_from")
        keyed.append((key, record, _names(record)))

    candidates = []
    for left, right in combinations(keyed,  2):
        left_key, a, a_names = left
        right_key, b, b_names = right
        if left_key[0] == right_key[0]:
            continue
        shared_names = sorted(a_names & b_names)
        if not shared_names:
            continue
        same_class = a["record_classification"] == b["record_classification"]
        same_namespace = a["source_namespace"] == b["source_namespace"]
        if same_class and same_namespace:
            continue
        shared_parents = sorted(set(a.get("source_parent_refs", [])) & set(b.get("source_parent_refs", [])))
        temporal = _temporal_signal(a, b)
        signals = ["exact_normalised_name_or_alias"]
        if same_class:
            signals.append("same_record_classification")
        else:
            signals.append("different_record_classifications")
        if shared_parents:
            signals.append("shared_source_parent_reference_unverified")
        if temporal == "overlapping_validity_periods":
            signals.append(temporal)
        elif temporal == "non_overlapping_validity_periods":
            signals.append(temporal)
        else:
            signals.append(temporal)

        # Ordinal work-queue tier only. No percentage or probability is implied.
        if same_class and shared_parents and temporal == "overlapping_validity_periods":
            tier = "priority_review"
        elif same_class and (shared_parents or temporal == "overlapping_validity_periods"):
            tier = "standard_review"
        else:
            tier = "cautious_review"
        candidates.append({
            "left": _record_key(a), "right": _record_key(b),
            "shared_normalised_names": shared_names,
            "discovery_tier": tier,
            "evidence_signals": signals,
            "shared_parent_source_refs": shared_parents,
            "temporal_signal": temporal,
            "left_classification": a["record_classification"],
            "right_classification": b["record_classification"],
            "left_namespace": a["source_namespace"],
            "right_namespace": b["source_namespace"],
            "decision": "human_review_required",
            "relationship_asserted": False,
            "permanent_anwani_id_assigned": False,
            "probability_or_confidence_score": None,
            "warning": "Discovery tier is not a probability. Verify source authority, parent identities, legal effect, dates, and licensed geometry before deciding."
        })
    return sorted(candidates, key=lambda row: (
        {"priority_review": 0, "standard_review": 1, "cautious_review": 2}[row["discovery_tier"]],
        row["left"]["source_ref"], row["left"]["source_record_ref"],
        row["right"]["source_ref"], row["right"]["source_record_ref"],
    ))
