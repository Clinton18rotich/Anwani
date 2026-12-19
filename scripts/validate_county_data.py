#!/usr/bin/env python3
"""Validate Anwani's published 47-county reference registers."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTIES_PATH = ROOT / "data" / "master" / "counties.json"
CODES_PATH = ROOT / "data" / "master" / "county-codes.json"
SOURCES_PATH = ROOT / "data" / "metadata" / "sources.json"


class DataQualityError(ValueError):
    """Raised when a master reference dataset violates its contract."""


def load_json(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, json.JSONDecodeError) as error:
        raise DataQualityError(f"Cannot load {path.relative_to(ROOT)}: {error}") from error
    if not isinstance(value, dict):
        raise DataQualityError(f"{path.relative_to(ROOT)} must contain a JSON object")
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise DataQualityError(message)


def validate_county_register(counties_doc: dict, sources_doc: dict) -> list[dict]:
    counties = counties_doc.get("counties")
    require(isinstance(counties, list), "counties must be an array")
    require(counties_doc.get("count") == 47 and len(counties) == 47,
            "county register must declare and contain exactly 47 records")

    source_ids = {
        item.get("source_id")
        for item in sources_doc.get("sources", [])
        if isinstance(item, dict)
    }
    ids, names, orders = set(), set(), set()
    for county in counties:
        require(isinstance(county, dict), "each county record must be an object")
        county_id = county.get("county_id")
        name = county.get("official_name")
        order = county.get("constitutional_schedule_order")
        require(isinstance(county_id, str) and re.fullmatch(r"KG-CTY-\d{4}", county_id),
                f"invalid county_id: {county_id!r}")
        require(isinstance(name, str) and name.strip(), f"{county_id}: official_name is required")
        require(isinstance(order, int) and not isinstance(order, bool) and 1 <= order <= 47,
                f"{county_id}: constitutional order must be 1..47")
        require(county_id not in ids, f"duplicate county_id: {county_id}")
        normalized_name = " ".join(name.casefold().split())
        require(normalized_name not in names, f"duplicate county name: {name}")
        require(order not in orders, f"duplicate constitutional order: {order}")
        require(county.get("entity_type") == "county", f"{county_id}: invalid entity_type")
        require(county.get("verification_status") in {"verified", "provisional", "disputed"},
                f"{county_id}: invalid verification status")
        refs = county.get("source_refs")
        require(isinstance(refs, list) and refs, f"{county_id}: source_refs are required")
        require(all(ref in source_ids for ref in refs),
                f"{county_id}: source_refs contains an unknown source")
        ids.add(county_id)
        names.add(normalized_name)
        orders.add(order)

    require(orders == set(range(1, 48)), "constitutional order must cover every value 1..47")
    return counties


def validate_county_codes(code_doc: dict, counties: list[dict], sources_doc: dict) -> None:
    records = code_doc.get("records")
    require(isinstance(records, list), "county-code records must be an array")
    require(code_doc.get("count") == 47 and len(records) == 47,
            "county-code register must declare and contain exactly 47 records")
    county_by_id = {item["county_id"]: item for item in counties}
    source_ids = {
        item.get("source_id")
        for item in sources_doc.get("sources", [])
        if isinstance(item, dict)
    }
    seen_ids, seen_counties, seen_orders = set(), set(), set()
    for record in records:
        require(isinstance(record, dict), "each county-code record must be an object")
        record_id = record.get("code_record_id")
        county_id = record.get("county_id")
        order = record.get("constitutional_order")
        require(isinstance(record_id, str) and re.fullmatch(r"KG-CTYCODE-\d{4}", record_id),
                f"invalid code_record_id: {record_id!r}")
        require(county_id in county_by_id, f"{record_id}: unknown county_id")
        require(county_id not in seen_counties, f"duplicate code mapping for {county_id}")
        require(order == county_by_id[county_id]["constitutional_schedule_order"],
                f"{record_id}: county order does not match county register")
        require(order not in seen_orders, f"duplicate code constitutional order: {order}")
        numeric = str(order)
        require(record.get("published_numeric_representation") == numeric,
                f"{record_id}: numeric representation does not match constitutional order")
        require(record.get("published_two_digit_representation") == f"{order:02d}",
                f"{record_id}: invalid two-digit representation")
        require(record.get("published_three_digit_representation") == f"{order:03d}",
                f"{record_id}: invalid three-digit representation")
        require(record.get("verification_status") in {"verified", "provisional", "disputed"},
                f"{record_id}: invalid verification status")
        for field in ("two_digit_source_refs", "three_digit_source_refs"):
            refs = record.get(field)
            require(isinstance(refs, list) and refs, f"{record_id}: {field} is required")
            require(all(ref in source_ids for ref in refs),
                    f"{record_id}: {field} contains an unknown source")
        seen_ids.add(record_id)
        seen_counties.add(county_id)
        seen_orders.add(order)
    require(len(seen_ids) == 47 and len(seen_counties) == 47,
            "county-code mappings must cover all 47 counties exactly once")


def validate_all() -> dict:
    counties_doc = load_json(COUNTIES_PATH)
    codes_doc = load_json(CODES_PATH)
    sources_doc = load_json(SOURCES_PATH)
    counties = validate_county_register(counties_doc, sources_doc)
    validate_county_codes(codes_doc, counties, sources_doc)
    return {
        "counties": len(counties),
        "county_code_mappings": len(codes_doc["records"]),
        "source_records": len(sources_doc.get("sources", [])),
        "status": "valid",
    }


if __name__ == "__main__":
    try:
        print(json.dumps(validate_all(), indent=2))
    except DataQualityError as error:
        print(f"DATA QUALITY ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
