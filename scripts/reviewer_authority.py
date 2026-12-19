"""Reviewer grant registry and decision authorisation policy.

This is an in-memory policy adapter for tests. It does not authenticate a
person, verify an organisation, or establish legal delegation.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import date, datetime, timezone
import re


class ReviewerAuthorityError(ValueError):
    pass


ROLES = {
    "community_reviewer": 1,
    "geography_reviewer": 2,
    "senior_geography_reviewer": 3,
    "competent_authority_representative": 4,
}
ACTIONS = {
    "submit_evidence": {"community_reviewer", "geography_reviewer", "senior_geography_reviewer", "competent_authority_representative"},
    "corroborate": {"geography_reviewer", "senior_geography_reviewer", "competent_authority_representative"},
    "confirm": {"competent_authority_representative"},
    "dispute": {"geography_reviewer", "senior_geography_reviewer", "competent_authority_representative"},
    "reject": {"senior_geography_reviewer", "competent_authority_representative"},
    "supersede": {"senior_geography_reviewer", "competent_authority_representative"},
    "request_more_evidence": {"geography_reviewer", "senior_geography_reviewer", "competent_authority_representative"},
}
REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")
SOURCE_RE = re.compile(r"^SRC-[0-9]{3}$")


def _day(value, field):
    if not isinstance(value, str):
        raise ReviewerAuthorityError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ReviewerAuthorityError(f"{field} must be an ISO date") from exc


def _instant(value, field):
    if not isinstance(value, str):
        raise ReviewerAuthorityError(f"{field} must be a timezone-aware timestamp")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReviewerAuthorityError(f"{field} must be a timezone-aware timestamp") from exc
    if result.tzinfo is None:
        raise ReviewerAuthorityError(f"{field} must be a timezone-aware timestamp")
    return result.astimezone(timezone.utc)


class InMemoryReviewerAuthorityRegistry:
    """Test adapter; grant and revocation events are append-only in memory."""

    def __init__(self):
        self._grants = []
        self._revocations = []
        self._event_ids = set()

    def grant(self, event):
        if not isinstance(event, dict):
            raise ReviewerAuthorityError("grant event must be an object")
        required = ("event_id", "principal_ref", "role", "issuer_ref",
                    "grant_basis", "valid_from", "recorded_at")
        for key in required:
            if key not in event:
                raise ReviewerAuthorityError(f"missing {key}")
        for key in ("event_id", "principal_ref", "issuer_ref"):
            if not isinstance(event[key], str) or not REF_RE.fullmatch(event[key]):
                raise ReviewerAuthorityError(f"invalid {key}")
        if event["role"] not in ROLES:
            raise ReviewerAuthorityError("unsupported reviewer role")
        if not isinstance(event["grant_basis"], str) or len(event["grant_basis"].strip()) < 10:
            raise ReviewerAuthorityError("grant_basis must explain the authority")
        start = _day(event["valid_from"], "valid_from")
        end = _day(event["valid_to"], "valid_to") if event.get("valid_to") is not None else None
        if end is not None and end < start:
            raise ReviewerAuthorityError("valid_to precedes valid_from")
        _instant(event["recorded_at"], "recorded_at")
        sources = event.get("source_refs", [])
        if not isinstance(sources, list) or any(not isinstance(x, str) for x in sources):
            raise ReviewerAuthorityError("source_refs must be an array of strings")
        if len(sources) != len(set(sources)):
            raise ReviewerAuthorityError("source_refs must be a unique array")
        if any(not SOURCE_RE.fullmatch(x) for x in sources):
            raise ReviewerAuthorityError("invalid source_refs")
        if event["event_id"] in self._event_ids:
            raise ReviewerAuthorityError("authority event ID already exists")
        if event["role"] == "competent_authority_representative":
            if not event.get("mandate_ref") or not event.get("mandate_basis"):
                raise ReviewerAuthorityError("competent authority grant requires mandate_ref and mandate_basis")
        item = deepcopy(event)
        item["source_refs"] = list(sources)
        self._grants.append(item)
        self._event_ids.add(event["event_id"])
        return deepcopy(item)

    def revoke(self, event):
        if not isinstance(event, dict):
            raise ReviewerAuthorityError("revocation event must be an object")
        for key in ("event_id", "grant_event_id", "principal_ref", "revoked_by", "reason", "recorded_at"):
            if key not in event:
                raise ReviewerAuthorityError(f"missing {key}")
        grant = next((g for g in self._grants if g["event_id"] == event["grant_event_id"]), None)
        if grant is None:
            raise ReviewerAuthorityError("unknown grant_event_id")
        if grant["principal_ref"] != event.get("principal_ref"):
            raise ReviewerAuthorityError("revocation principal does not match grant")
        for key in ("event_id", "revoked_by"):
            if not isinstance(event[key], str) or not REF_RE.fullmatch(event[key]):
                raise ReviewerAuthorityError(f"invalid {key}")
        if event["event_id"] in self._event_ids:
            raise ReviewerAuthorityError("authority event ID already exists")
        if not isinstance(event["reason"], str) or len(event["reason"].strip()) < 10:
            raise ReviewerAuthorityError("revocation reason is required")
        when = _instant(event["recorded_at"], "recorded_at")
        if when < _instant(grant["recorded_at"], "recorded_at"):
            raise ReviewerAuthorityError("revocation cannot predate grant")
        if any(r["grant_event_id"] == event["grant_event_id"] for r in self._revocations):
            raise ReviewerAuthorityError("grant has already been revoked")
        item = deepcopy(event)
        self._revocations.append(item)
        self._event_ids.add(event["event_id"])
        return deepcopy(item)

    def authorise(self, principal_ref, action, on_date, source_ref=None, recorded_as_of=None):
        if action not in ACTIONS:
            raise ReviewerAuthorityError("unsupported action")
        day = _day(on_date, "on_date")
        cutoff = _instant(recorded_as_of, "recorded_as_of") if recorded_as_of else None
        matches = []
        revoked = {r["grant_event_id"] for r in self._revocations
                   if cutoff is None or _instant(r["recorded_at"], "recorded_at") <= cutoff}
        for grant in self._grants:
            if grant["principal_ref"] != principal_ref or grant["role"] not in ACTIONS[action]:
                continue
            if grant["event_id"] in revoked:
                continue
            if _day(grant["valid_from"], "valid_from") > day:
                continue
            end = _day(grant["valid_to"], "valid_to") if grant.get("valid_to") else None
            if end is not None and end < day:
                continue
            if grant.get("source_refs") and source_ref not in grant["source_refs"]:
                continue
            if cutoff and _instant(grant["recorded_at"], "recorded_at") > cutoff:
                continue
            matches.append(grant)
        if not matches:
            raise ReviewerAuthorityError("principal has no active grant for this action, date and source")
        # Return only the minimum necessary authority reference, not private grant evidence.
        chosen = max(matches, key=lambda g: ROLES[g["role"]])
        return {"principal_ref": principal_ref, "role": chosen["role"],
                "grant_event_id": chosen["event_id"], "issuer_ref": chosen["issuer_ref"]}

    def events(self):
        return {"grants": deepcopy(self._grants), "revocations": deepcopy(self._revocations)}

def authorise_decision(registry, decision):
    """Verify the decision principal held the required grant when it was recorded.

    Both source namespaces are checked. The recorded timestamp is also used as
    the knowledge-time cutoff, preventing later grants from legitimising an
    earlier decision retroactively.
    """
    if not isinstance(decision, dict):
        raise ReviewerAuthorityError("decision must be an object")
    action = decision.get("decision")
    if action not in ACTIONS:
        raise ReviewerAuthorityError("unsupported decision action")
    recorded = _instant(decision.get("recorded_at"), "recorded_at")
    principal = decision.get("reviewer_ref")
    if not isinstance(principal, str) or not principal:
        raise ReviewerAuthorityError("reviewer_ref is required")
    authorisations = []
    for source_ref in (decision.get("from_source_ref"), decision.get("to_source_ref")):
        result = registry.authorise(
            principal, action, recorded.date().isoformat(), source_ref,
            recorded_as_of=recorded.isoformat(),
        )
        authorisations.append(result)
    if any(item["role"] != decision.get("reviewer_role") for item in authorisations):
        raise ReviewerAuthorityError("decision reviewer_role does not match active grant")
    return authorisations
