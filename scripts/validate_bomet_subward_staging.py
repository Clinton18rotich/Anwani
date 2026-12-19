#!/usr/bin/env python3
"""Validate Bomet's historical sub-ward staffing source snapshots.

These are source-derived operational references, not a legal boundary register.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data/metadata/sources.json"
FILES = {
    "2021": ROOT / "data/staging/bomet-subward-candidates-2021.json",
    "2026_base": ROOT / "data/staging/bomet-subward-candidates-2026.json",
    "2026_addendum": ROOT / "data/staging/bomet-subward-candidates-2026-addendum.json",
}


class BometStagingError(ValueError):
    pass


def load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BometStagingError(f"Cannot load {path.relative_to(ROOT)}: {exc}") from exc
    if not isinstance(value, dict):
        raise BometStagingError(f"{path.relative_to(ROOT)} must be a JSON object")
    return value


def validate() -> dict:
    sources_doc = load(SOURCES)
    sources = sources_doc.get("sources")
    if not isinstance(sources, list):
        raise BometStagingError("sources.sources must be a list")
    source_ids = [item.get("source_id") for item in sources if isinstance(item, dict)]
    if len(source_ids) != len(set(source_ids)):
        raise BometStagingError("source register contains duplicate source_id values")
    source_map = {item["source_id"]: item for item in sources if isinstance(item, dict)}

    datasets = {name: load(path) for name, path in FILES.items()}
    expected = {"2021": ("SRC-026", 80), "2026_base": ("SRC-029", 182), "2026_addendum": ("SRC-031", 4)}
    all_ids: set[str] = set()
    for name, (source_ref, count) in expected.items():
        data = datasets[name]
        rows = data.get("candidates")
        if not isinstance(rows, list) or len(rows) != count:
            raise BometStagingError(f"{name} must contain exactly {count} candidate rows")
        if data.get("source_ref") != source_ref or source_ref not in source_map:
            raise BometStagingError(f"{name} has missing or incorrect source reference")
        for row in rows:
            record_id = row.get("source_record_id")
            if not isinstance(record_id, str) or record_id in all_ids:
                raise BometStagingError(f"{name} has missing or duplicate source_record_id: {record_id}")
            all_ids.add(record_id)
            if row.get("source_ref") != source_ref:
                raise BometStagingError(f"{record_id} has mismatched source_ref")
            if row.get("permanent_anwani_id") is not None:
                raise BometStagingError(f"{record_id} must not have a permanent Anwani ID")
            if row.get("geometry_status") != "NO_BOUNDARY_DATA":
                raise BometStagingError(f"{record_id} must remain without boundary geometry")
            if row.get("verification_status") != "SOURCE_TRANSCRIBED_UNVERIFIED":
                raise BometStagingError(f"{record_id} must remain unverified")

    base = datasets["2026_base"]
    if [row.get("item_number") for row in base["candidates"]] != list(range(1, 183)):
        raise BometStagingError("2026 base item numbers must run sequentially from 1 to 182")
    if base.get("advertised_positions") != 182:
        raise BometStagingError("2026 base advertised_positions must equal 182")

    addendum = datasets["2026_addendum"]
    if addendum.get("additional_positions") != 4:
        raise BometStagingError("2026 addendum must declare four additional posts")
    if addendum.get("combined_advertised_positions_if_additive") != 186:
        raise BometStagingError("2026 combined recruitment plan must reconcile to 186")
    expected_tuples = [
        ("Chepalungu", "Siongiroi", "Siongiroi"),
        ("Sotik", "Kapletundo", "Lelechwet"),
        ("Konoin", "Kimulot", "Mugenyi"),
        ("Bomet East", "Kembu", "Mogoma"),
    ]
    actual_tuples = [
        (row.get("raw_sub_county_label"), row.get("raw_parent_ward_label"), row.get("raw_sub_ward_label"))
        for row in addendum["candidates"]
    ]
    if actual_tuples != expected_tuples:
        raise BometStagingError("2026 addendum tuples differ from the four published rows")

    return {
        "source_ids_unique": True,
        "historical_2021_candidates": 80,
        "2026_base_candidates": 182,
        "2026_additional_candidates": 4,
        "combined_2026_recruitment_posts_if_additive": 186,
        "candidate_ids_unique": len(all_ids) == 266,
        "permanent_ids_assigned": 0,
        "boundary_geometries_invented": 0,
        "status": "valid",
    }


if __name__ == "__main__":
    try:
        print(json.dumps(validate(), indent=2))
    except BometStagingError as exc:
        print(f"BOMET STAGING ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
