"""Source-aware forward geocoding from place names to candidate coordinates.

Discovery only: it does not choose an identity, verify an address, or prove
that a coordinate is an entrance or a reachable delivery destination.
"""
from __future__ import annotations

from datetime import date
import math

from scripts.national_gazetteer_search import GazetteerSearchError, NationalGazetteerSearch
from scripts.place_registry import Principal

class ForwardGeocodingError(ValueError):
    pass

MAX_RECORDS = 10000
PRIVATE_CLASSES = {"private_residential", "restricted_operational", "confidential_access"}
ALLOWED_PRIVACY = {"public_reference", "public_listing", *PRIVATE_CLASSES}

def _date(value, field, required=False):
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise ForwardGeocodingError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ForwardGeocodingError(f"{field} must be an ISO date") from exc

def _coordinate(value, field, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ForwardGeocodingError(f"{field} must be a finite number")
    try:
        valid = math.isfinite(value) and low <= value <= high
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise ForwardGeocodingError(f"{field} is outside the supported range")
    return float(value)

class ForwardGeocodingService:
    def __init__(self, records):
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ForwardGeocodingError(f"records must be a list of at most {MAX_RECORDS}")
        self._records = []
        seen = set()
        for index, raw in enumerate(records):
            if not isinstance(raw, dict):
                raise ForwardGeocodingError(f"records[{index}] must be an object")
            for field in ("source_ref", "source_record_ref", "source_name", "source_namespace",
                          "record_classification", "source_release", "privacy_class", "discoverability"):
                if not isinstance(raw.get(field), str) or not raw[field].strip():
                    raise ForwardGeocodingError(f"records[{index}] requires {field}")
            key = (raw["source_ref"], raw["source_record_ref"])
            if key in seen:
                raise ForwardGeocodingError("duplicate source-scoped place reference")
            seen.add(key)
            if raw["privacy_class"] not in ALLOWED_PRIVACY:
                raise ForwardGeocodingError(f"records[{index}] has unsupported privacy_class")
            if raw["discoverability"] not in {"public", "restricted", "not_discoverable"}:
                raise ForwardGeocodingError(f"records[{index}] has invalid discoverability")
            start = _date(raw.get("valid_from"), f"records[{index}].valid_from", required=True)
            end = _date(raw.get("valid_to"), f"records[{index}].valid_to")
            if end is not None and end < start:
                raise ForwardGeocodingError(f"records[{index}] has reversed validity dates")
            lat = _coordinate(raw.get("latitude"), f"records[{index}].latitude", -90, 90)
            lon = _coordinate(raw.get("longitude"), f"records[{index}].longitude", -180, 180)
            accuracy = raw.get("horizontal_accuracy_m")
            if accuracy is not None:
                accuracy = _coordinate(accuracy, f"records[{index}].horizontal_accuracy_m", 0, 100000)
            aliases = raw.get("aliases", [])
            if not isinstance(aliases, list) or any(not isinstance(a, str) or not a.strip() for a in aliases):
                raise ForwardGeocodingError(f"records[{index}].aliases must be non-empty strings")
            self._records.append({
                "source_ref": raw["source_ref"], "source_record_ref": raw["source_record_ref"],
                "source_name": raw["source_name"], "source_namespace": raw["source_namespace"],
                "record_classification": raw["record_classification"],
                "source_release": raw["source_release"], "source_status": raw.get("source_status"),
                "privacy_class": raw["privacy_class"], "discoverability": raw["discoverability"],
                "aliases": list(aliases), "latitude": lat, "longitude": lon,
                "horizontal_accuracy_m": accuracy, "valid_from": start.isoformat(),
                "valid_to": end.isoformat() if end else None,
                "coordinate_source_ref": raw.get("coordinate_source_ref", raw["source_ref"]),
                "coordinate_method": raw.get("coordinate_method", "source_supplied"),
            })

    def search(self, query, *, as_of_date, namespaces=None, classifications=None,
               limit=25, principal=None, include_restricted=False):
        if not isinstance(as_of_date, str):
            raise ForwardGeocodingError("as_of_date must be an ISO date")
        try:
            cutoff = date.fromisoformat(as_of_date)
        except ValueError as exc:
            raise ForwardGeocodingError("as_of_date must be an ISO date") from exc
        if not isinstance(include_restricted, bool):
            raise ForwardGeocodingError("include_restricted must be a boolean")
        if include_restricted and (not isinstance(principal, Principal) or
                                   "places:private:read" not in principal.scopes):
            raise ForwardGeocodingError("restricted geocoding requires an authenticated principal with places:private:read")

        eligible = []
        for record in self._records:
            start = date.fromisoformat(record["valid_from"])
            end = date.fromisoformat(record["valid_to"]) if record["valid_to"] else None
            if cutoff < start or (end is not None and cutoff > end):
                continue
            if record["discoverability"] == "not_discoverable":
                continue
            restricted = record["discoverability"] == "restricted" or record["privacy_class"] in PRIVATE_CLASSES
            if restricted and not include_restricted:
                continue
            eligible.append({
                "source_ref": record["source_ref"], "source_record_ref": record["source_record_ref"],
                "source_name": record["source_name"], "source_namespace": record["source_namespace"],
                "record_classification": record["record_classification"],
                "source_status": record["source_status"], "aliases": record["aliases"],
            })
        try:
            matches = NationalGazetteerSearch(eligible).search(
                query, namespaces=namespaces, classifications=classifications, limit=limit
            )
        except GazetteerSearchError as exc:
            raise ForwardGeocodingError(str(exc)) from exc

        by_key = {(r["source_ref"], r["source_record_ref"]): r for r in self._records}
        results = []
        for hit in matches["results"]:
            source = hit["source_record"]
            record = by_key[(source["source_ref"], source["source_record_ref"])]
            results.append({
                "source": {"source_ref": record["source_ref"],
                           "source_record_ref": record["source_record_ref"],
                           "source_release": record["source_release"],
                           "source_status": record["source_status"]},
                "place": {"name": record["source_name"], "namespace": record["source_namespace"],
                          "classification": record["record_classification"],
                          "privacy_class": record["privacy_class"]},
                "match": hit["match"],
                "location": {"latitude": record["latitude"], "longitude": record["longitude"],
                             "coordinate_reference_system": "EPSG:4326",
                             "horizontal_accuracy_m": record["horizontal_accuracy_m"],
                             "coordinate_source_ref": record["coordinate_source_ref"],
                             "coordinate_method": record["coordinate_method"]},
                "valid_from": record["valid_from"], "valid_to": record["valid_to"],
                "identity_assigned": False, "address_verified": False,
                "entrance_resolved": False, "delivery_reachability_resolved": False,
            })
        ambiguous = len(results) > 1
        return {
            "query": query, "as_of_date": cutoff.isoformat(), "results": results,
            "result_count": len(results), "total_matches": matches["total_matches"],
            "has_more": matches["has_more"], "resolution": "no_match" if not results else ("ambiguous" if ambiguous else "single_candidate"),
            "search_method": matches["search_method"], "fuzzy_matching_used": False,
            "namespaces_merged": False, "identity_inferred": False,
            "national_coverage_claimed": False,
        }
