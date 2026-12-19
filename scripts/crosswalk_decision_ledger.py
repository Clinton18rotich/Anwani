"""Append-only in-memory foundation for reviewed administrative crosswalk decisions.

Production persistence, reviewer authentication and evidence storage are intentionally
not implemented here. This module validates decision records and preserves revisions.
"""
from __future__ import annotations
import re
from datetime import date, datetime, timezone
from copy import deepcopy

class DecisionLedgerError(ValueError):
    pass

RELATIONSHIPS = {"same_entity", "contains", "part_of", "overlaps", "adjacent_to",
                 "historical_successor_of", "historical_predecessor_of",
                 "name_variant_of", "staffing_serves", "unresolved_candidate"}
STATUSES = {"candidate", "corroborated", "authoritatively_confirmed", "disputed", "rejected", "superseded"}
DECISIONS = {"corroborate", "confirm", "dispute", "reject", "supersede", "request_more_evidence"}
ROLES = {"geography_reviewer", "senior_geography_reviewer", "competent_authority_representative"}
DECISION_STATUS = {
    "corroborate": "corroborated",
    "confirm": "authoritatively_confirmed",
    "dispute": "disputed",
    "reject": "rejected",
    "supersede": "superseded",
}
SOURCE_RE = re.compile(r"^SRC-[0-9]{3}$")
RECORD_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")

def _date(value, field, nullable=True):
    if value is None and nullable: return None
    if not isinstance(value, str): raise DecisionLedgerError(f"{field} must be an ISO date")
    try: return date.fromisoformat(value)
    except ValueError as exc: raise DecisionLedgerError(f"{field} must be an ISO date") from exc

def _timestamp(value, field):
    if not isinstance(value, str): raise DecisionLedgerError(f"{field} must be an ISO timestamp")
    try: parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc: raise DecisionLedgerError(f"{field} must be an ISO timestamp") from exc
    if parsed.tzinfo is None: raise DecisionLedgerError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)

def validate_decision(decision, registered_sources):
    if not isinstance(decision, dict): raise DecisionLedgerError("decision must be an object")
    required = ("decision_id", "relationship_id", "from_source_ref", "from_record_ref",
                "to_source_ref", "to_record_ref", "relationship_type", "decision",
                "resulting_status", "reviewer_ref", "reviewer_role", "reason",
                "evidence_refs", "valid_from", "valid_to", "recorded_at")
    for field in required:
        if field not in decision: raise DecisionLedgerError(f"missing {field}")
    for field in ("decision_id", "relationship_id"):
        if not isinstance(decision[field], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}", decision[field]):
            raise DecisionLedgerError(f"invalid {field}")
    for field in ("from_source_ref", "to_source_ref"):
        if decision[field] not in registered_sources or not SOURCE_RE.fullmatch(decision[field]):
            raise DecisionLedgerError(f"unregistered {field}")
    for field in ("from_record_ref", "to_record_ref"):
        if not isinstance(decision[field], str) or not RECORD_REF_RE.fullmatch(decision[field]):
            raise DecisionLedgerError(f"invalid {field}")
    if decision["relationship_type"] not in RELATIONSHIPS: raise DecisionLedgerError("unsupported relationship_type")
    if decision["decision"] not in DECISIONS: raise DecisionLedgerError("unsupported decision")
    if decision["resulting_status"] not in STATUSES: raise DecisionLedgerError("unsupported resulting_status")
    if decision["reviewer_role"] not in ROLES: raise DecisionLedgerError("reviewer role is not authorised for this ledger")
    if not isinstance(decision["reviewer_ref"], str) or not decision["reviewer_ref"].strip(): raise DecisionLedgerError("reviewer_ref is required")
    if not isinstance(decision["reason"], str) or len(decision["reason"].strip()) < 10: raise DecisionLedgerError("reason must contain at least 10 characters")
    refs = decision["evidence_refs"]
    if not isinstance(refs, list) or not refs: raise DecisionLedgerError("at least one evidence reference is required")
    for item in refs:
        if not isinstance(item, dict) or item.get("source_ref") not in registered_sources or not SOURCE_RE.fullmatch(str(item.get("source_ref", ""))):
            raise DecisionLedgerError("each evidence reference requires a registered source_ref")
        if not isinstance(item.get("source_record_ref"), str) or not RECORD_REF_RE.fullmatch(item["source_record_ref"]):
            raise DecisionLedgerError("each evidence reference requires a source_record_ref")
        if not isinstance(item.get("evidence_location"), str) or not item["evidence_location"].strip():
            raise DecisionLedgerError("each evidence reference requires a precise evidence_location")
    start, end = _date(decision["valid_from"], "valid_from"), _date(decision["valid_to"], "valid_to")
    if start and end and end < start: raise DecisionLedgerError("valid_to precedes valid_from")
    _timestamp(decision["recorded_at"], "recorded_at")
    expected_status = DECISION_STATUS.get(decision["decision"])
    if expected_status and decision["resulting_status"] != expected_status:
        raise DecisionLedgerError(f"{decision['decision']} decision must result in {expected_status} status")
    if decision["decision"] == "supersede":
        supersedes = decision.get("supersedes_decision_id")
        if not isinstance(supersedes, str) or not supersedes.strip():
            raise DecisionLedgerError("supersede decision requires supersedes_decision_id")
    elif decision.get("supersedes_decision_id") is not None:
        raise DecisionLedgerError("supersedes_decision_id is only valid for supersede decisions")
    if decision["resulting_status"] == "authoritatively_confirmed":
        if decision["decision"] != "confirm": raise DecisionLedgerError("authoritative status requires confirm decision")
        if decision["reviewer_role"] != "competent_authority_representative": raise DecisionLedgerError("authoritative confirmation requires competent authority role")
        if not decision.get("authority_basis") or not str(decision["authority_basis"]).strip(): raise DecisionLedgerError("authoritative confirmation requires authority_basis")
    if decision["resulting_status"] == "rejected" and decision["decision"] != "reject": raise DecisionLedgerError("rejected status requires reject decision")
    if decision["resulting_status"] == "disputed" and decision["decision"] != "dispute": raise DecisionLedgerError("disputed status requires dispute decision")
    return deepcopy(decision)

class InMemoryDecisionLedger:
    """Append-only test/domain adapter. Not a durable production ledger."""
    def __init__(self, registered_sources):
        self.registered_sources = frozenset(registered_sources)
        self._events = []
        self._ids = set()
    def append(self, decision):
        item = validate_decision(decision, self.registered_sources)
        if item["decision_id"] in self._ids: raise DecisionLedgerError("decision_id already exists")
        if self._events and _timestamp(item["recorded_at"], "recorded_at") < _timestamp(self._events[-1]["recorded_at"], "recorded_at"):
            raise DecisionLedgerError("recorded_at cannot move backwards")
        if item["decision"] == "supersede":
            prior_id = item["supersedes_decision_id"]
            prior = next((event for event in self._events if event["decision_id"] == prior_id), None)
            if prior is None:
                raise DecisionLedgerError("superseded decision does not exist")
            if prior["relationship_id"] != item["relationship_id"]:
                raise DecisionLedgerError("superseded decision must belong to the same relationship")
            if (prior["from_source_ref"], prior["from_record_ref"], prior["to_source_ref"],
                prior["to_record_ref"], prior["relationship_type"]) != (
                item["from_source_ref"], item["from_record_ref"], item["to_source_ref"],
                item["to_record_ref"], item["relationship_type"]):
                raise DecisionLedgerError("superseding decision must preserve relationship endpoints and type")
            if any(event.get("supersedes_decision_id") == prior_id for event in self._events):
                raise DecisionLedgerError("decision has already been superseded")
            if _timestamp(item["recorded_at"], "recorded_at") <= _timestamp(prior["recorded_at"], "recorded_at"):
                raise DecisionLedgerError("superseding decision must be recorded later")
        self._events.append(item)
        self._ids.add(item["decision_id"])
        return deepcopy(item)
    def list_events(self, relationship_id=None):
        rows = self._events if relationship_id is None else [e for e in self._events if e["relationship_id"] == relationship_id]
        return deepcopy(rows)
