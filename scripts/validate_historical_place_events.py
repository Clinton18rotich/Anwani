#!/usr/bin/env python3
"""Validate staged historical place identity events without inventing history."""
from __future__ import annotations
import json, re, sys
from datetime import date, datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/staging/historical-place-events.json"
SOURCES=ROOT/"data/metadata/sources.json"
class HistoricalEventError(ValueError): pass

def _date(value, label):
    try: return date.fromisoformat(value)
    except (TypeError, ValueError) as exc: raise HistoricalEventError(f"{label} must be an ISO date") from exc

def validate(doc, sources_doc):
    policy=doc.get("policy",{})
    required={"no_name_only_identity_matching":True,"no_unproven_successor_links":True,"preserve_valid_time_and_recorded_time":True,"source_evidence_required":True,"authoritative_confirmation_required_for_official_claims":True}
    for k,v in required.items():
        if policy.get(k)!=v: raise HistoricalEventError(f"policy.{k} must be {v!r}")
    if not isinstance(policy.get("historical_events_loaded"),int) or policy["historical_events_loaded"]<0:
        raise HistoricalEventError("policy.historical_events_loaded must be a non-negative integer")
    if not isinstance(doc.get("events"),list): raise HistoricalEventError("events must be a list")
    known={x.get("source_id") for x in sources_doc.get("sources",[]) if isinstance(x,dict)}
    seen=set()
    allowed={"renamed","split","merged","abolished","transferred","boundary_adjusted","administrative_reclassified","identity_confirmed"}
    statuses={"candidate","corroborated","authoritatively_confirmed","disputed","rejected","superseded"}
    for e in doc["events"]:
        eid=e.get("event_id","")
        if not re.fullmatch(r"AHE-[A-Z0-9-]{8,}",eid) or eid in seen: raise HistoricalEventError(f"invalid or duplicate event_id: {eid}")
        seen.add(eid)
        if e.get("event_type") not in allowed: raise HistoricalEventError(f"{eid}: invalid event_type")
        if e.get("status") not in statuses: raise HistoricalEventError(f"{eid}: invalid status")
        subjects=e.get("subject_place_ids"); successors=e.get("successor_place_ids")
        if not isinstance(subjects,list) or not subjects or len(set(subjects))!=len(subjects): raise HistoricalEventError(f"{eid}: subject_place_ids must be non-empty and unique")
        if not isinstance(successors,list) or len(set(successors))!=len(successors): raise HistoricalEventError(f"{eid}: successor_place_ids must be unique")
        for pid in subjects+successors:
            if not re.fullmatch(r"ANW-[A-Z0-9-]{8,}",pid): raise HistoricalEventError(f"{eid}: invalid permanent place ID {pid}")
        typ=e["event_type"]
        if typ=="split" and len(successors)<2: raise HistoricalEventError(f"{eid}: split requires at least two successors")
        if typ=="merged" and (len(subjects)<2 or len(successors)!=1): raise HistoricalEventError(f"{eid}: merge requires multiple subjects and one successor")
        if typ=="renamed" and (len(subjects)!=1 or len(successors)!=1 or subjects[0]!=successors[0]):
            raise HistoricalEventError(f"{eid}: rename must preserve the same continuous place identity")
        if typ=="split" and set(subjects).intersection(successors):
            raise HistoricalEventError(f"{eid}: split successors must have distinct new place identities")
        if typ=="merged" and set(subjects).intersection(successors):
            raise HistoricalEventError(f"{eid}: merge successor must have a distinct place identity")
        if typ=="abolished" and successors: raise HistoricalEventError(f"{eid}: abolition cannot invent a successor")
        start=_date(e.get("valid_from"),f"{eid}.valid_from")
        end=e.get("valid_to")
        if end is not None and _date(end,f"{eid}.valid_to")<start: raise HistoricalEventError(f"{eid}: valid_to precedes valid_from")
        try: datetime.fromisoformat(e.get("recorded_at","").replace("Z","+00:00"))
        except (TypeError,ValueError): raise HistoricalEventError(f"{eid}.recorded_at must be ISO date-time")
        refs=e.get("evidence_refs")
        if not isinstance(refs,list) or not refs or len(set(refs))!=len(refs): raise HistoricalEventError(f"{eid}: evidence_refs must be non-empty and unique")
        unknown=set(refs)-known
        if unknown: raise HistoricalEventError(f"{eid}: unknown source refs {sorted(unknown)}")
        if len(e.get("relationship_note",""))<10: raise HistoricalEventError(f"{eid}: relationship_note must explain the evidence")
        if e["status"]=="authoritatively_confirmed":
            if not e.get("review_role") or not e.get("reviewed_at"): raise HistoricalEventError(f"{eid}: authoritative confirmation requires review_role and reviewed_at")
            try: datetime.fromisoformat(e["reviewed_at"].replace("Z","+00:00"))
            except (TypeError,ValueError): raise HistoricalEventError(f"{eid}.reviewed_at must be ISO date-time")
    if policy["historical_events_loaded"]!=len(doc["events"]): raise HistoricalEventError("policy.historical_events_loaded must equal event count")
    return {"events":len(doc["events"]),"registered_sources":len(known),"status":"valid"}

def validate_all():
    return validate(json.loads(DATA.read_text(encoding="utf-8")),json.loads(SOURCES.read_text(encoding="utf-8")))
if __name__=="__main__":
    try: print(json.dumps(validate_all(),indent=2))
    except (HistoricalEventError,OSError,json.JSONDecodeError) as exc: print(f"HISTORICAL EVENT ERROR: {exc}",file=sys.stderr); raise SystemExit(1)
