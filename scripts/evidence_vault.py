"""Validate and govern immutable evidence manifests for Anwani.

This module stores metadata only. Binary evidence belongs in a separately
secured object store; this code never fetches or publishes evidence bytes.
"""
from __future__ import annotations
from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import re

EVIDENCE_TYPES = {"gazette_notice","legal_instrument","county_register","knbs_dataset",
                  "historical_map","boundary_document","community_photo",
                  "community_observation","other"}
PRIVACY = {"public","restricted","confidential","personal_data"}
LICENCES = {"redistribution_permitted","permission_required","reference_only",
            "restricted","unknown","public_domain"}
STATUSES = {"submitted","quarantined","reviewed","accepted","disputed","rejected","superseded"}
REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")
HASH_RE = re.compile(r"^[a-f0-9]{64}$")
SOURCE_RE = re.compile(r"^SRC-[0-9]{3}$")


class EvidenceVaultError(ValueError):
    pass


def validate_manifest(item, known_sources=None, known_evidence=None):
    if not isinstance(item, dict):
        raise EvidenceVaultError("evidence manifest must be an object")
    required = ("evidence_id","evidence_type","title","source_ref","source_record_ref",
                "sha256","media_type","byte_size","storage_ref","privacy_class",
                "licence_status","status","captured_at","submitted_by","evidence_location")
    for field in required:
        if field not in item:
            raise EvidenceVaultError(f"missing {field}")
    for field in ("evidence_id","source_record_ref","storage_ref","submitted_by"):
        if not isinstance(item[field], str) or not item[field].strip() or not REF_RE.fullmatch(item[field]):
            raise EvidenceVaultError(f"invalid {field}")
    location = item["evidence_location"]
    if (not isinstance(location, str) or not location.strip() or len(location) > 500
            or any(ord(char) < 32 or ord(char) == 127 for char in location)):
        raise EvidenceVaultError("invalid evidence_location")
    if not re.fullmatch(r"^AEV-[A-Za-z0-9][A-Za-z0-9._-]{0,195}$", item["evidence_id"]):
        raise EvidenceVaultError("evidence_id must use the AEV- namespace")
    if item["storage_ref"].startswith(("http://","https://","file://")) or ".." in item["storage_ref"].split("/"):
        raise EvidenceVaultError("storage_ref must be a private object-store reference")
    if item["evidence_type"] not in EVIDENCE_TYPES:
        raise EvidenceVaultError("unsupported evidence_type")
    if not isinstance(item["title"], str) or not item["title"].strip() or len(item["title"]) > 300:
        raise EvidenceVaultError("title must be a non-empty string of at most 300 characters")
    if not isinstance(item["source_ref"], str) or not SOURCE_RE.fullmatch(item["source_ref"]):
        raise EvidenceVaultError("invalid source_ref")
    if known_sources is not None and item["source_ref"] not in known_sources:
        raise EvidenceVaultError("source_ref is not registered")
    if not isinstance(item["sha256"], str) or not HASH_RE.fullmatch(item["sha256"]):
        raise EvidenceVaultError("sha256 must be a lowercase SHA-256 digest")
    if not isinstance(item["media_type"], str) or not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", item["media_type"]):
        raise EvidenceVaultError("invalid media_type")
    size = item["byte_size"]
    if not isinstance(size, int) or isinstance(size, bool) or not 0 <= size <= 2**63-1:
        raise EvidenceVaultError("byte_size must be a non-negative integer")
    if item["privacy_class"] not in PRIVACY:
        raise EvidenceVaultError("invalid privacy_class")
    if item["licence_status"] not in LICENCES:
        raise EvidenceVaultError("invalid licence_status")
    if item["status"] not in {"submitted","quarantined"}:
        raise EvidenceVaultError("initial evidence status must be submitted or quarantined")
    try:
        captured = datetime.fromisoformat(item["captured_at"].replace("Z","+00:00"))
    except (ValueError, TypeError, AttributeError) as exc:
        raise EvidenceVaultError("captured_at must be ISO date-time") from exc
    if captured.tzinfo is None:
        raise EvidenceVaultError("captured_at must include timezone")
    if item.get("valid_from") is not None:
        try: start = date.fromisoformat(item["valid_from"])
        except (ValueError, TypeError) as exc: raise EvidenceVaultError("valid_from must be ISO date") from exc
    else: start = None
    if item.get("valid_to") is not None:
        try: end = date.fromisoformat(item["valid_to"])
        except (ValueError, TypeError) as exc: raise EvidenceVaultError("valid_to must be ISO date") from exc
        if start and end < start: raise EvidenceVaultError("valid_to precedes valid_from")
    parent = item.get("supersedes_evidence_id")
    if parent is not None:
        if not isinstance(parent, str) or not REF_RE.fullmatch(parent):
            raise EvidenceVaultError("invalid supersedes_evidence_id")
        if known_evidence is not None and parent not in known_evidence:
            raise EvidenceVaultError("superseded evidence record does not exist")
        if parent == item["evidence_id"]:
            raise EvidenceVaultError("evidence cannot supersede itself")
    if item["privacy_class"] in {"restricted","confidential","personal_data"} and item.get("public_url"):
        raise EvidenceVaultError("restricted or personal evidence cannot have a public URL")
    if item["licence_status"] in {"permission_required","restricted","unknown","reference_only"} and item.get("redistribution_enabled") is True:
        raise EvidenceVaultError("licence status does not permit redistribution")
    if item["status"] == "accepted" and item["licence_status"] == "unknown":
        raise EvidenceVaultError("evidence with unknown licence cannot be accepted for republication")
    return deepcopy(item)


class InMemoryEvidenceVault:
    """Append-only metadata test adapter; not a binary object store."""

    def __init__(self, known_sources=None):
        self.known_sources = set(known_sources or [])
        self._records = {}
        self._events = []

    def register(self, manifest):
        item = validate_manifest(manifest, self.known_sources or None, self._records)
        if item["evidence_id"] in self._records:
            raise EvidenceVaultError("evidence_id already exists")
        if item.get("supersedes_evidence_id") and item["supersedes_evidence_id"] not in self._records:
            raise EvidenceVaultError("superseded evidence record does not exist")
        self._records[item["evidence_id"]] = deepcopy(item)
        registered_at = item.get("recorded_at", item["captured_at"])
        try:
            registered_time = datetime.fromisoformat(registered_at.replace("Z", "+00:00"))
        except (ValueError, TypeError, AttributeError) as exc:
            del self._records[item["evidence_id"]]
            raise EvidenceVaultError("recorded_at must be ISO date-time") from exc
        if registered_time.tzinfo is None:
            del self._records[item["evidence_id"]]
            raise EvidenceVaultError("recorded_at must include timezone")
        self._events.append({"event":"registered","evidence_id":item["evidence_id"],
                             "at":registered_time.astimezone(timezone.utc).isoformat()})
        return deepcopy(item)

    def record_review(self, evidence_id, status, reviewer_ref, reason, recorded_at):
        if evidence_id not in self._records:
            raise EvidenceVaultError("unknown evidence_id")
        if status not in {"quarantined","reviewed","accepted","disputed","rejected","superseded"}:
            raise EvidenceVaultError("invalid review status")
        previous_status=self._records[evidence_id]["status"]
        allowed={
            "submitted":{"quarantined"},
            "quarantined":{"reviewed","rejected"},
            "reviewed":{"accepted","disputed","rejected"},
            "disputed":{"reviewed","accepted","rejected"},
            "accepted":{"disputed","superseded"},
        }
        if status not in allowed.get(previous_status,set()):
            raise EvidenceVaultError(f"invalid evidence status transition: {previous_status} to {status}")
        if not isinstance(reviewer_ref,str) or not REF_RE.fullmatch(reviewer_ref):
            raise EvidenceVaultError("invalid reviewer_ref")
        if not isinstance(reason,str) or len(reason.strip()) < 10:
            raise EvidenceVaultError("review reason is required")
        try: instant = datetime.fromisoformat(recorded_at.replace("Z","+00:00"))
        except (ValueError,TypeError,AttributeError) as exc: raise EvidenceVaultError("recorded_at must be ISO date-time") from exc
        if instant.tzinfo is None: raise EvidenceVaultError("recorded_at must include timezone")
        previous = [e for e in self._events if e["evidence_id"] == evidence_id]
        if previous and instant < datetime.fromisoformat(previous[-1]["at"]):
            raise EvidenceVaultError("evidence event time cannot move backwards")
        event = {"event":"review_status_changed","evidence_id":evidence_id,
                 "status":status,"reviewer_ref":reviewer_ref,"reason":reason,
                 "at":instant.astimezone(timezone.utc).isoformat()}
        self._events.append(event)
        self._records[evidence_id]["status"] = status
        return deepcopy(event)

    def record_event(self, evidence_id, event_type, actor_ref, purpose, recorded_at, metadata=None, reason=None):
        if evidence_id not in self._records:
            raise EvidenceVaultError("unknown evidence_id")
        if event_type not in {"integrity_checked","access_granted","accessed","exported","licence_reviewed"}:
            raise EvidenceVaultError("unsupported evidence event type")
        if not isinstance(actor_ref,str) or not REF_RE.fullmatch(actor_ref):
            raise EvidenceVaultError("invalid actor_ref")
        if not isinstance(purpose,str) or not purpose.strip() or len(purpose) > 500:
            raise EvidenceVaultError("event purpose is required")
        if metadata is not None and not isinstance(metadata,dict):
            raise EvidenceVaultError("event metadata must be an object")
        try: instant = datetime.fromisoformat(recorded_at.replace("Z","+00:00"))
        except (ValueError,TypeError,AttributeError) as exc: raise EvidenceVaultError("recorded_at must be ISO date-time") from exc
        if instant.tzinfo is None: raise EvidenceVaultError("recorded_at must include timezone")
        previous = [e for e in self._events if e["evidence_id"] == evidence_id]
        if previous and instant < datetime.fromisoformat(previous[-1]["at"]):
            raise EvidenceVaultError("evidence event time cannot move backwards")
        event = {"event":"audit","evidence_id":evidence_id,"event_type":event_type,
                 "actor_ref":actor_ref,"purpose":purpose,"reason":reason,
                 "metadata":deepcopy(metadata or {}),
                 "at":instant.astimezone(timezone.utc).isoformat()}
        self._events.append(event)
        return deepcopy(event)

    def get(self, evidence_id):
        item = self._records.get(evidence_id)
        return deepcopy(item) if item else None

    def events(self, evidence_id):
        return deepcopy([e for e in self._events if e["evidence_id"] == evidence_id])


def sha256_bytes(data):
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("data must be bytes-like")
    return hashlib.sha256(bytes(data)).hexdigest()
