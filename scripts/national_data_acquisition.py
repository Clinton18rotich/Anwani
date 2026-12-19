"""Governed intake and readiness checks for national geographic source material.

This module does not download data or infer legal permission. It validates
human-recorded acquisition decisions and received package manifests before
they can enter the existing staging/ingestion tools.
"""
from __future__ import annotations
from datetime import date, datetime
import hashlib
import re

SOURCE_RE = re.compile(r"^SRC-[0-9]{3}$")
PACKAGE_RE = re.compile(r"^ANW-PKG-[A-Z0-9-]{4,64}$")
REQUEST_RE = re.compile(r"^ANW-REQ-[A-Z0-9-]{4,64}$")
REQUEST_STATES = {"planned","submitted","response_received","permission_review",
                  "ready_for_ingestion","on_hold","declined","closed"}
LICENCES = {"redistribution_permitted","permission_required","reference_only",
            "restricted","unknown","public_domain"}
DATA_CLASSES = {"administrative_register","village_gazetteer","census_village_reference",
                "census_enumeration_area","boundary_geometry","historical_map",
                "legal_instrument","crosswalk","metadata_only"}
FORBIDDEN_CLASSES = {"household_names","national_id_numbers","personal_phone_numbers",
                     "household_questionnaires","identifiable_household_coordinates",
                     "personal_elder_records","payment_details"}


class AcquisitionError(ValueError):
    pass


def _instant(value, field, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value,str):
        raise AcquisitionError(f"{field} must be an ISO date-time")
    try: result = datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc: raise AcquisitionError(f"{field} must be an ISO date-time") from exc
    if result.tzinfo is None:
        raise AcquisitionError(f"{field} must include a timezone")
    return result


def validate_request(item, known_sources):
    if not isinstance(item,dict):
        raise AcquisitionError("request must be an object")
    for field in ("request_id","source_ref","custodian","target_dataset","request_type",
                  "requested_data_classes","status","personal_data_exclusions"):
        if field not in item: raise AcquisitionError(f"missing {field}")
    if not isinstance(item["request_id"],str) or not REQUEST_RE.fullmatch(item["request_id"]):
        raise AcquisitionError("invalid request_id")
    if item["source_ref"] not in known_sources:
        raise AcquisitionError("request source_ref is not registered")
    for field in ("custodian","target_dataset","request_type"):
        if not isinstance(item[field],str) or not item[field].strip() or len(item[field])>300:
            raise AcquisitionError(f"{field} is required")
    if item["status"] not in REQUEST_STATES:
        raise AcquisitionError("invalid request status")
    classes=item["requested_data_classes"]
    if not isinstance(classes,list) or not classes or any(x not in DATA_CLASSES for x in classes):
        raise AcquisitionError("requested_data_classes contains unsupported values")
    exclusions=item["personal_data_exclusions"]
    if not isinstance(exclusions,list) or any(x not in FORBIDDEN_CLASSES for x in exclusions):
        raise AcquisitionError("personal_data_exclusions must explicitly name excluded classes")
    submitted=_instant(item.get("submitted_at"),"submitted_at",True)
    response=_instant(item.get("response_at"),"response_at",True)
    if item["status"] in {"submitted","response_received","permission_review","ready_for_ingestion","declined","closed"} and submitted is None:
        raise AcquisitionError("submitted_at is required after submission")
    if item["status"] in {"response_received","permission_review","ready_for_ingestion","declined","closed"} and response is None:
        raise AcquisitionError("response_at is required after a custodian response")
    if item["status"]=="ready_for_ingestion":
        if item.get("licence_status") not in LICENCES:
            raise AcquisitionError("ready request requires a recorded licence assessment")
        if item.get("licence_status") in {"permission_required","restricted","unknown","reference_only"} and item.get("written_permission_ref") is None:
            raise AcquisitionError("ready request requires written permission or a permitted licence")
        if item.get("custodian_release_ref") is None:
            raise AcquisitionError("ready request requires a custodian release reference")
    return item


def validate_package(item, known_sources, request_ids):
    if not isinstance(item,dict): raise AcquisitionError("package must be an object")
    required=("package_id","request_id","source_ref","source_record_set","sha256",
              "byte_size","media_type","received_at","storage_ref","licence_status",
              "privacy_assessment","custodian_release_ref")
    for field in required:
        if field not in item: raise AcquisitionError(f"missing {field}")
    if not isinstance(item["package_id"],str) or not PACKAGE_RE.fullmatch(item["package_id"]):
        raise AcquisitionError("invalid package_id")
    if item["request_id"] not in request_ids: raise AcquisitionError("package request is not registered")
    if item["source_ref"] not in known_sources: raise AcquisitionError("package source is not registered")
    if not isinstance(item["source_record_set"],str) or not item["source_record_set"].strip():
        raise AcquisitionError("source_record_set is required")
    if not isinstance(item["sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",item["sha256"]):
        raise AcquisitionError("sha256 must be lowercase SHA-256")
    if not isinstance(item["byte_size"],int) or isinstance(item["byte_size"],bool) or item["byte_size"]<0:
        raise AcquisitionError("byte_size must be a non-negative integer")
    if not isinstance(item["media_type"],str) or not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+",item["media_type"]):
        raise AcquisitionError("invalid media_type")
    _instant(item["received_at"],"received_at")
    storage=item["storage_ref"]
    if not isinstance(storage,str) or not storage.startswith("private://") or ".." in storage.split("/"):
        raise AcquisitionError("package must use a private storage reference")
    if item["licence_status"] not in LICENCES: raise AcquisitionError("invalid licence_status")
    if item["privacy_assessment"] not in {"public_source_reviewed","restricted_source","personal_data_excluded","pending_review"}:
        raise AcquisitionError("invalid privacy_assessment")
    if not isinstance(item["custodian_release_ref"],str) or not item["custodian_release_ref"].strip():
        raise AcquisitionError("custodian_release_ref is required")
    forbidden=set(item.get("detected_data_classes",[])) & FORBIDDEN_CLASSES
    if forbidden: raise AcquisitionError("package contains prohibited personal-data classes: "+", ".join(sorted(forbidden)))
    if item["licence_status"] in {"permission_required","restricted","unknown","reference_only"} and item.get("redistribution_enabled") is True:
        raise AcquisitionError("package licence does not permit redistribution")
    return item


def validate_acquisition_ledger(ledger, sources_doc):
    if not isinstance(ledger,dict) or not isinstance(ledger.get("requests"),list) or not isinstance(ledger.get("packages"),list):
        raise AcquisitionError("ledger must contain request and package arrays")
    sources={item.get("source_id") for item in sources_doc.get("sources",[]) if isinstance(item,dict)}
    request_ids=set()
    for request in ledger["requests"]:
        validate_request(request,sources)
        if request["request_id"] in request_ids:
            raise AcquisitionError("duplicate acquisition request_id")
        request_ids.add(request["request_id"])
    package_ids=set()
    for package in ledger["packages"]:
        validate_package(package,sources,request_ids)
        if package["package_id"] in package_ids:
            raise AcquisitionError("duplicate acquisition package_id")
        package_ids.add(package["package_id"])
        request=next(x for x in ledger["requests"] if x["request_id"]==package["request_id"])
        if request["status"]!="ready_for_ingestion":
            raise AcquisitionError("package request is not ready for ingestion")
        if request["source_ref"]!=package["source_ref"]:
            raise AcquisitionError("package source does not match acquisition request")
    if ledger.get("requests_loaded")!=len(ledger["requests"]):
        raise AcquisitionError("requests_loaded must match request count")
    if ledger.get("packages_received")!=len(ledger["packages"]):
        raise AcquisitionError("packages_received must match package count")
    if ledger.get("external_requests_sent") is not False:
        raise AcquisitionError("this foundation must not claim external requests were sent")
    return {"requests":len(request_ids),"packages":len(package_ids),
            "external_requests_sent":False,"status":"valid"}


def verify_package_bytes(manifest, content, max_bytes=2*1024*1024*1024):
    if not isinstance(content,(bytes,bytearray,memoryview)):
        raise AcquisitionError("package content must be bytes")
    raw=bytes(content)
    if len(raw)>max_bytes: raise AcquisitionError("package exceeds configured size limit")
    if len(raw)!=manifest["byte_size"]: raise AcquisitionError("package byte size mismatch")
    if hashlib.sha256(raw).hexdigest()!=manifest["sha256"]:
        raise AcquisitionError("package SHA-256 mismatch")
    return {"package_id":manifest["package_id"],"sha256":manifest["sha256"],
            "byte_size":len(raw),"integrity":"verified","ingestion_status":"not_started"}


def validate_all():
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    with (root/"data/staging/national-data-acquisition-ledger.json").open(encoding="utf-8") as stream:
        ledger=json.load(stream)
    with (root/"data/metadata/sources.json").open(encoding="utf-8") as stream:
        sources=json.load(stream)
    return validate_acquisition_ledger(ledger,sources)


if __name__=="__main__":
    import json
    try:
        print(json.dumps(validate_all(),indent=2))
    except AcquisitionError as error:
        raise SystemExit(f"NATIONAL ACQUISITION ERROR: {error}")
