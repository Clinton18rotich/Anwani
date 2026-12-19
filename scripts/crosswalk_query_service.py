"""Evidence-aware read service for source-scoped administrative crosswalk records.

This service performs exact source-key lookup only. It does not fuzzy-match names,
merge namespaces, infer equivalence, or promote a relationship.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime


class CrosswalkQueryError(ValueError):
    pass


def _valid_date(value, field, nullable=True):
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        raise CrosswalkQueryError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise CrosswalkQueryError(f"{field} must be an ISO date") from exc


def _valid_timestamp(value, field):
    if not isinstance(value, str):
        raise CrosswalkQueryError(f"{field} must be a timezone-aware ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CrosswalkQueryError(f"{field} must be a timezone-aware ISO timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CrosswalkQueryError(f"{field} must be a timezone-aware ISO timestamp")
    return parsed


def _source_key(source_ref, record_ref):
    return (source_ref, record_ref)


class CrosswalkQueryService:
    """Read-only query facade over source observations and an append-only decision ledger."""

    def __init__(self, source_records, decision_ledger):
        if not callable(getattr(decision_ledger, "list_events", None)):
            raise TypeError("decision_ledger must provide list_events")
        self._ledger = decision_ledger
        self._records = {}
        for index, raw in enumerate(source_records):
            if not isinstance(raw, dict):
                raise CrosswalkQueryError(f"source_records[{index}] must be an object")
            source_ref = raw.get("source_ref")
            record_ref = raw.get("source_record_ref")
            namespace = raw.get("namespace")
            classification = raw.get("classification")
            if not isinstance(source_ref, str) or not source_ref.startswith("SRC-"):
                raise CrosswalkQueryError(f"source_records[{index}] has invalid source_ref")
            if not isinstance(record_ref, str) or not record_ref.strip():
                raise CrosswalkQueryError(f"source_records[{index}] has invalid source_record_ref")
            if not isinstance(namespace, str) or not namespace.strip():
                raise CrosswalkQueryError(f"source_records[{index}] requires a namespace")
            if not isinstance(classification, str) or not classification.strip():
                raise CrosswalkQueryError(f"source_records[{index}] requires a classification")
            key = _source_key(source_ref, record_ref)
            if key in self._records:
                raise CrosswalkQueryError("duplicate source-scoped record reference")
            start = _valid_date(raw.get("valid_from"), f"source_records[{index}].valid_from")
            end = _valid_date(raw.get("valid_to"), f"source_records[{index}].valid_to")
            if start and end and end < start:
                raise CrosswalkQueryError(f"source_records[{index}] has reversed validity")
            self._records[key] = deepcopy(raw)

    def get_record(self, source_ref, source_record_ref, *, as_of_date=None, known_as_of=None):
        """Fetch one exact source record and its evidence-linked relationship history."""
        if not isinstance(source_ref, str) or not isinstance(source_record_ref, str):
            raise CrosswalkQueryError("source_ref and source_record_ref are required")
        cutoff = _valid_date(as_of_date, "as_of_date") if as_of_date is not None else None
        known_cutoff = _valid_timestamp(known_as_of, "known_as_of") if known_as_of is not None else None
        raw = self._records.get(_source_key(source_ref, source_record_ref))
        if raw is None:
            return {
                "found": False, "source_record": None, "relationships": [],
                "relationship_count": 0, "identity_inferred": False,
                "namespaces_merged": False,
            }
        start = _valid_date(raw.get("valid_from"), "valid_from")
        end = _valid_date(raw.get("valid_to"), "valid_to")
        if cutoff and ((start and start > cutoff) or (end and end < cutoff)):
            return {
                "found": False, "source_record": None, "relationships": [],
                "relationship_count": 0, "identity_inferred": False,
                "namespaces_merged": False, "outside_valid_time": True,
            }
        records = []
        for event in self._ledger.list_events():
            recorded = _valid_timestamp(event.get("recorded_at"), "decision.recorded_at")
            if known_cutoff and recorded > known_cutoff:
                continue
            if cutoff:
                rel_start = _valid_date(event.get("valid_from"), "decision.valid_from")
                rel_end = _valid_date(event.get("valid_to"), "decision.valid_to")
                if (rel_start and rel_start > cutoff) or (rel_end and rel_end < cutoff):
                    continue
            left = _source_key(event.get("from_source_ref"), event.get("from_record_ref"))
            right = _source_key(event.get("to_source_ref"), event.get("to_record_ref"))
            if _source_key(source_ref, source_record_ref) not in (left, right):
                continue
            records.append(deepcopy(event))
        grouped = {}
        for event in records:
            grouped.setdefault(event["relationship_id"], []).append(event)
        relationships = []
        for relationship_id, events in grouped.items():
            events.sort(key=lambda item: (_valid_timestamp(item["recorded_at"], "recorded_at"), item["decision_id"]))
            latest = events[-1]
            relationships.append({
                "relationship_id": relationship_id,
                "from": {"source_ref": latest["from_source_ref"], "source_record_ref": latest["from_record_ref"]},
                "to": {"source_ref": latest["to_source_ref"], "source_record_ref": latest["to_record_ref"]},
                "relationship_type": latest["relationship_type"],
                "current_assertion_status": latest["resulting_status"],
                "latest_decision_id": latest["decision_id"],
                "decision_history": events,
                "evidence_refs": latest["evidence_refs"],
                "valid_from": latest["valid_from"],
                "valid_to": latest["valid_to"],
                "recorded_at": latest["recorded_at"],
            })
        relationships.sort(key=lambda item: (item["relationship_type"], item["relationship_id"]))
        return {
            "found": True,
            "source_record": deepcopy(raw),
            "relationships": relationships,
            "relationship_count": len(relationships),
            "as_of_date": cutoff.isoformat() if cutoff else None,
            "known_as_of": known_cutoff.isoformat() if known_cutoff else None,
            "identity_inferred": False,
            "namespaces_merged": False,
            "name_match_used": False,
        }
