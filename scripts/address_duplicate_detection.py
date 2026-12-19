"""Conservative duplicate-candidate detection for private address records.

This module ranks pairs for human review only. It never merges identities,
changes records, or returns coordinates or private address text.
"""
from __future__ import annotations

import math


class DuplicateDetectionError(ValueError):
    pass


MAX_RECORDS = 5000
MAX_SEARCH_RADIUS_M = 1000.0
EARTH_RADIUS_M = 6_371_008.8

# Nearby features that normally represent different addressable identities.
RELATED_FEATURES = {
    frozenset(("building", "building_entrance")): "possible_entrance_of",
    frozenset(("farm", "farm_entrance")): "possible_entrance_of",
    frozenset(("residence", "building")): "possible_dwelling_in",
}
COMPARABLE_FEATURES = {
    "residence", "building", "building_entrance", "apartment_unit",
    "farm", "farm_entrance", "business", "warehouse",
    "institution", "collection_point", "other",
}


def _finite_number(value, field, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DuplicateDetectionError(f"{field} must be a finite number")
    try:
        valid = math.isfinite(value) and minimum <= value <= maximum
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise DuplicateDetectionError(f"{field} is outside the supported range")
    return float(value)


def _distance_m(a_lat, a_lon, b_lat, b_lon):
    lat1, lat2 = math.radians(a_lat), math.radians(b_lat)
    dlat = lat2 - lat1
    dlon = math.radians(b_lon - a_lon)
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(hav)))


def _validate_record(record):
    if not isinstance(record, dict):
        raise DuplicateDetectionError("each address must be an object")
    address_id = record.get("address_id")
    if not isinstance(address_id, str) or not address_id.startswith("ANW-"):
        raise DuplicateDetectionError("each address must have an Anwani ID")
    feature = record.get("feature_type")
    if not isinstance(feature, str) or feature not in COMPARABLE_FEATURES:
        raise DuplicateDetectionError("unsupported address feature type")
    lat = _finite_number(record.get("latitude"), "latitude", -90, 90)
    lon = _finite_number(record.get("longitude"), "longitude", -180, 180)
    accuracy = record.get("horizontal_accuracy_m")
    if accuracy is not None:
        accuracy = _finite_number(accuracy, "horizontal_accuracy_m", 0, 100000)
    return {"address_id": address_id, "feature_type": feature,
            "latitude": lat, "longitude": lon, "accuracy": accuracy}


def generate_duplicate_candidates(addresses, search_radius_m=100.0):
    """Return proximity candidates without coordinates or automatic decisions.

    The accuracy sum is a conservative combined radius, not a statistical
    confidence interval. Missing accuracy produces a cautious review tier.
    """
    radius = _finite_number(search_radius_m, "search_radius_m", 1, MAX_SEARCH_RADIUS_M)
    if not isinstance(addresses, (list, tuple)) or len(addresses) > MAX_RECORDS:
        raise DuplicateDetectionError(f"addresses must be a list of at most {MAX_RECORDS} records")
    records = [_validate_record(item) for item in addresses]
    ids = [item["address_id"] for item in records]
    if len(ids) != len(set(ids)):
        raise DuplicateDetectionError("address IDs must be unique within one comparison batch")

    candidates = []
    for i, left in enumerate(records):
        for right in records[i + 1:]:
            if left["address_id"] == right["address_id"]:
                continue
            feature_pair = frozenset((left["feature_type"], right["feature_type"]))
            if left["feature_type"] != right["feature_type"]:
                hint = RELATED_FEATURES.get(feature_pair)
                if hint and left["latitude"] is not None and right["latitude"] is not None:
                    distance = _distance_m(left["latitude"], left["longitude"], right["latitude"], right["longitude"])
                    if distance <= radius:
                        candidates.append({
                            "address_id": left["address_id"], "candidate_address_id": right["address_id"],
                            "candidate_type": "possible_related_feature", "relationship_hint": hint,
                            "review_tier": "cautious_review",
                            "distance_band": "within_search_radius",
                            "reason_codes": ["different_feature_classes", "nearby_coordinates"],
                            "automatic_merge": False,
                        })
                continue
            distance = _distance_m(left["latitude"], left["longitude"], right["latitude"], right["longitude"])
            if distance > radius:
                continue
            if left["accuracy"] is None or right["accuracy"] is None:
                tier = "cautious_review"
                reasons = ["nearby_coordinates", "horizontal_accuracy_incomplete"]
            elif distance <= left["accuracy"] + right["accuracy"] + 5.0:
                tier = "priority_review"
                reasons = ["same_feature_class", "distance_within_combined_accuracy_buffer"]
            else:
                tier = "standard_review"
                reasons = ["same_feature_class", "nearby_coordinates"]
            candidates.append({
                "address_id": left["address_id"], "candidate_address_id": right["address_id"],
                "candidate_type": "possible_duplicate", "relationship_hint": None,
                "review_tier": tier,
                "distance_band": "within_combined_accuracy_buffer" if "distance_within_combined_accuracy_buffer" in reasons else "within_search_radius",
                "reason_codes": reasons, "automatic_merge": False,
            })
    return sorted(candidates, key=lambda item: (
        {"priority_review": 0, "standard_review": 1, "cautious_review": 2}[item["review_tier"]],
        item["address_id"], item["candidate_address_id"],
    ))
