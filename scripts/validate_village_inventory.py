#!/usr/bin/env python3
"""Validate the Kenya Village Registry source-acquisition tracker."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTIES_PATH = ROOT / "data" / "master" / "counties.json"
SOURCES_PATH = ROOT / "data" / "metadata" / "sources.json"
TRACKER_PATH = ROOT / "data" / "staging" / "village-source-inventory.json"


class VillageInventoryError(ValueError):
    """Raised when the village acquisition tracker violates its contract."""


def load(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, json.JSONDecodeError) as error:
        raise VillageInventoryError(f"Cannot load {path.relative_to(ROOT)}: {error}") from error
    if not isinstance(value, dict):
        raise VillageInventoryError(f"{path.relative_to(ROOT)} must be a JSON object")
    return value


def validate_village_inventory(
    counties_doc: dict, sources_doc: dict, tracker: dict
) -> dict:
    counties = counties_doc.get("counties")
    if not isinstance(counties, list) or len(counties) != 47:
        raise VillageInventoryError("authoritative county register must contain 47 counties")

    sources = {
        item.get("source_id"): item
        for item in sources_doc.get("sources", [])
        if isinstance(item, dict) and isinstance(item.get("source_id"), str)
    }
    expected_policy = {
        "national_coverage_claimed": False,
        "no_inferred_villages": True,
        "census_household_level_data_excluded": True,
        "classification_systems_separate": True,
    }
    policy = tracker.get("policy")
    if not isinstance(policy, dict):
        raise VillageInventoryError("policy must be an object")
    for key, expected in expected_policy.items():
        if policy.get(key) is not expected:
            raise VillageInventoryError(f"policy.{key} must be {expected}")
    if policy.get("village_records_loaded") != 0:
        raise VillageInventoryError("village_records_loaded must remain zero until sourced records are reviewed")

    for source in tracker.get("priority_sources", []):
        source_ref = source.get("source_ref")
        if source_ref not in sources:
            raise VillageInventoryError(f"unknown source reference: {source_ref}")
        if source.get("custodian") != sources[source_ref].get("authority") and source_ref != "SRC-004":
            raise VillageInventoryError(f"{source_ref}: custodian does not match source register")

    workstreams = tracker.get("county_workstreams")
    if not isinstance(workstreams, list) or len(workstreams) != 47:
        raise VillageInventoryError("county_workstreams must contain exactly 47 counties")

    expected = {
        item["county_id"]: (item["official_name"], item["constitutional_schedule_order"])
        for item in counties
    }
    seen = set()
    for item in workstreams:
        county_id = item.get("county_id")
        if county_id not in expected:
            raise VillageInventoryError(f"unknown county_id: {county_id}")
        if county_id in seen:
            raise VillageInventoryError(f"duplicate county workstream: {county_id}")
        if (item.get("county_name"), item.get("constitutional_order")) != expected[county_id]:
            raise VillageInventoryError(f"{county_id}: county name/order mismatch")
        if item.get("release_status") != "not_started":
            raise VillageInventoryError(f"{county_id}: release_status must remain not_started until acquisition")
        seen.add(county_id)

    if seen != set(expected):
        raise VillageInventoryError("county workstreams do not cover all 47 counties")
    return {
        "counties": len(workstreams),
        "registered_priority_sources": len(tracker.get("priority_sources", [])),
        "village_records_loaded": 0,
        "national_coverage_claimed": False,
        "status": "valid",
    }


def validate_all() -> dict:
    return validate_village_inventory(
        load(COUNTIES_PATH), load(SOURCES_PATH), load(TRACKER_PATH)
    )


if __name__ == "__main__":
    try:
        print(json.dumps(validate_all(), indent=2))
    except VillageInventoryError as error:
        print(f"VILLAGE INVENTORY ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
