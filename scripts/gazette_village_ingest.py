#!/usr/bin/env python3
"""Convert reviewed Gazette/register CSV extracts into non-authoritative staging records.

This tool does not scrape websites, OCR PDFs, infer missing villages, merge
records, or promote a candidate to verified. Human extraction must retain the
source page/notice reference and source-specific reuse permission.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTIES_PATH = ROOT / "data/master/counties.json"
SOURCES_PATH = ROOT / "data/metadata/sources.json"
NAMESPACE = uuid.UUID("ee9f52d7-7e93-4d3c-ae0a-9cb18f0d0a6b")
CLASSIFICATIONS = {
    "national_admin_village",
    "county_village_unit",
    "locally_recognised_settlement",
    "census_village_reference",
    "census_enumeration_area",
}
REQUIRED_COLUMNS = {
    "source_id",
    "source_record_ref",
    "record_classification",
    "official_name",
    "county_id",
    "source_page",
}
OPTIONAL_COLUMNS = {
    "gazette_notice_no",
    "gazette_date",
    "effective_from",
    "parent_admin_subcounty_ref",
    "parent_division_ref",
    "parent_location_ref",
    "parent_sub_location_ref",
    "parent_county_subcounty_ref",
    "parent_ward_ref",
    "source_table",
    "geometry_ref",
    "source_notes",
}


class GazetteIngestError(ValueError):
    """Raised when a staged source extract violates its contract."""


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise GazetteIngestError(f"{path} must contain a JSON object")
    return value


def normalise_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(value.split())


def validate_iso_date(value: str, field: str, row_number: int) -> None:
    if value:
        try:
            date.fromisoformat(value)
        except ValueError as error:
            raise GazetteIngestError(
                f"row {row_number}: {field} must use YYYY-MM-DD"
            ) from error


def ingest_rows(rows: list[dict], counties_doc: dict, sources_doc: dict) -> dict:
    counties = {
        item.get("county_id"): item
        for item in counties_doc.get("counties", [])
        if isinstance(item, dict)
    }
    sources = {
        item.get("source_id"): item
        for item in sources_doc.get("sources", [])
        if isinstance(item, dict)
    }
    if len(counties) != 47:
        raise GazetteIngestError("county master must contain exactly 47 counties")

    seen_source_refs = set()
    candidates = []
    exceptions = []
    name_index = defaultdict(list)

    for index, raw in enumerate(rows, start=2):
        row = {str(k): (v or "").strip() for k, v in raw.items() if k is not None}
        missing = sorted(field for field in REQUIRED_COLUMNS if not row.get(field))
        if missing:
            raise GazetteIngestError(f"row {index}: missing required fields: {', '.join(missing)}")

        source_id = row["source_id"]
        if source_id not in sources:
            raise GazetteIngestError(f"row {index}: unregistered source_id {source_id}")
        if row["county_id"] not in counties:
            raise GazetteIngestError(f"row {index}: unknown county_id {row['county_id']}")
        if row["record_classification"] not in CLASSIFICATIONS:
            raise GazetteIngestError(
                f"row {index}: unsupported classification {row['record_classification']}"
            )
        if row["source_record_ref"] in seen_source_refs:
            raise GazetteIngestError(
                f"row {index}: duplicate source_record_ref {row['source_record_ref']}"
            )
        seen_source_refs.add(row["source_record_ref"])

        for field in ("gazette_date", "effective_from"):
            validate_iso_date(row.get(field, ""), field, index)

        if row["record_classification"] == "national_admin_village":
            if not row.get("parent_sub_location_ref"):
                exceptions.append({
                    "row": index,
                    "code": "PARENT_SUB_LOCATION_UNRESOLVED",
                    "message": "National administrative village has no source-backed sub-location reference.",
                })
        elif row["record_classification"] == "county_village_unit":
            if not row.get("parent_ward_ref"):
                exceptions.append({
                    "row": index,
                    "code": "PARENT_WARD_UNRESOLVED",
                    "message": "County village unit has no source-backed ward reference.",
                })

        candidate_id = str(uuid.uuid5(NAMESPACE, f"{source_id}:{row['source_record_ref']}"))
        candidate = {
            "candidate_id": candidate_id,
            "entity_type": "village_or_settlement_candidate",
            "record_classification": row["record_classification"],
            "official_name": row["official_name"],
            "county_id": row["county_id"],
            "source_refs": [source_id],
            "source_record_ref": row["source_record_ref"],
            "source_document": sources[source_id].get("document"),
            "source_page": row["source_page"],
            "source_table": row.get("source_table") or None,
            "gazette_notice_no": row.get("gazette_notice_no") or None,
            "gazette_date": row.get("gazette_date") or None,
            "effective_from": row.get("effective_from") or None,
            "parent_refs": {
                key: row.get(key) or None
                for key in (
                    "parent_admin_subcounty_ref",
                    "parent_division_ref",
                    "parent_location_ref",
                    "parent_sub_location_ref",
                    "parent_county_subcounty_ref",
                    "parent_ward_ref",
                )
            },
            "geometry_ref": row.get("geometry_ref") or None,
            "source_notes": row.get("source_notes") or None,
            "verification": {
                "status": "DISCOVERED",
                "source_authenticity": "NOT_REVIEWED",
                "name": "NOT_REVIEWED",
                "classification": "NOT_REVIEWED",
                "parent_relationships": "NOT_REVIEWED",
                "geometry": "NOT_REVIEWED",
            },
            "review_required": True,
        }
        candidates.append(candidate)
        key = (row["county_id"], row["record_classification"], normalise_name(row["official_name"]))
        name_index[key].append(candidate_id)

    duplicate_candidates = [
        {
            "county_id": key[0],
            "record_classification": key[1],
            "normalised_name": key[2],
            "candidate_ids": ids,
            "decision": "REVIEW_REQUIRED_NO_AUTOMATIC_MERGE",
        }
        for key, ids in name_index.items()
        if len(ids) > 1
    ]

    return {
        "dataset": "Anwani Kenya Village Registry — staging",
        "schema_version": "0.1.0",
        "status": "STAGING_ONLY",
        "national_coverage_claimed": False,
        "records_are_verified": False,
        "candidate_count": len(candidates),
        "candidates": candidates,
        "exceptions": exceptions,
        "duplicate_candidates": duplicate_candidates,
        "safeguards": {
            "no_name_based_auto_merge": True,
            "no_inferred_records": True,
            "no_census_household_data": True,
            "no_automatic_verification": True,
        },
    }


def read_csv(path: Path) -> list[dict]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise GazetteIngestError("CSV must include a header row")
            missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames))
            if missing:
                raise GazetteIngestError(f"CSV missing required columns: {', '.join(missing)}")
            unknown = set(reader.fieldnames) - REQUIRED_COLUMNS - OPTIONAL_COLUMNS
            if unknown:
                raise GazetteIngestError(f"CSV contains unsupported columns: {', '.join(sorted(unknown))}")
            return list(reader)
    except OSError as error:
        raise GazetteIngestError(f"Cannot read {path}: {error}") from error



SOURCE_NAMESPACE_BY_CLASSIFICATION = {
    "national_admin_village": "national_government_register",
    "county_village_unit": "county_government_register",
    "locally_recognised_settlement": "local_community_record",
    "census_village_reference": "census_cartography",
    "census_enumeration_area": "census_cartography",
}


def to_gazetteer_observations(staging, captured_at, privacy_assessment,
                               licence_assessment):
    """Map reviewed extract rows into source-observation records only.

    This deliberately does not create crosswalk relationships or Anwani IDs.
    Rights and privacy are explicit caller decisions, never inferred here.
    """
    if not isinstance(staging, dict) or staging.get("status") != "STAGING_ONLY":
        raise GazetteIngestError("input must be a STAGING_ONLY Gazette extract")
    if not isinstance(captured_at, str) or not captured_at.strip():
        raise GazetteIngestError("captured_at is required")
    try:
        from datetime import datetime
        parsed = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
    except ValueError as error:
        raise GazetteIngestError("captured_at must be ISO date-time") from error
    if parsed.tzinfo is None:
        raise GazetteIngestError("captured_at must include a timezone")
    if privacy_assessment not in {
        "public_source_reviewed", "restricted_source",
        "personal_data_excluded", "pending_review"
    }:
        raise GazetteIngestError("invalid privacy_assessment")
    if licence_assessment not in {
        "redistribution_permitted", "permission_required",
        "reference_only", "restricted", "pending_review"
    }:
        raise GazetteIngestError("invalid licence_assessment")

    observations = []
    for candidate in staging.get("candidates", []):
        classification = candidate["record_classification"]
        source_ref = candidate["source_refs"][0]
        parents = list(dict.fromkeys(value for value in candidate["parent_refs"].values() if value))
        observations.append({
            "source_record_ref": candidate["source_record_ref"],
            "source_ref": source_ref,
            "source_namespace": SOURCE_NAMESPACE_BY_CLASSIFICATION[classification],
            "record_classification": classification,
            "source_name": candidate["official_name"],
            "source_status": "transcribed_candidate",
            "source_parent_refs": parents,
            "effective_from": candidate.get("effective_from"),
            "effective_to": None,
            "captured_at": captured_at,
            "evidence_location": candidate["source_page"],
            "geometry_ref": candidate.get("geometry_ref"),
            "geometry_source_ref": source_ref if candidate.get("geometry_ref") else None,
            "privacy_assessment": privacy_assessment,
            "licence_assessment": licence_assessment,
            "anwani_place_id": None,
            "notes": candidate.get("source_notes") or "",
        })
    return {
        "registry": "Anwani National Historical Gazetteer — source observations",
        "version": "0.1.0",
        "status": "STAGING_ONLY",
        "policy": {
            "place_records_loaded": len(observations),
            "national_coverage_claimed": False,
            "permanent_anwani_ids_assigned": 0,
            "no_name_only_identity_matching": True,
            "source_names_preserved_verbatim": True,
            "administrative_namespaces_separate": True,
            "no_geometry_inferred": True,
            "no_household_level_census_data": True,
            "no_unlicensed_source_republication": True,
        },
        "records": observations,
        "relationships": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Human-reviewed source extract CSV")
    parser.add_argument("--output", required=True, type=Path, help="Staging JSON output path")
    parser.add_argument("--gazetteer-output", type=Path,
                        help="Optional separate national gazetteer source-observation output")
    parser.add_argument("--captured-at", help="Timezone-aware ISO timestamp for extraction")
    parser.add_argument("--privacy-assessment",
                        choices=["public_source_reviewed", "restricted_source", "personal_data_excluded", "pending_review"])
    parser.add_argument("--licence-assessment",
                        choices=["redistribution_permitted", "permission_required", "reference_only", "restricted", "pending_review"])
    args = parser.parse_args()
    try:
        result = ingest_rows(
            read_csv(args.input),
            load_json(COUNTIES_PATH),
            load_json(SOURCES_PATH),
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({
            "status": result["status"],
            "candidate_count": result["candidate_count"],
            "exception_count": len(result["exceptions"]),
            "duplicate_groups": len(result["duplicate_candidates"]),
            "output": str(args.output),\n            "gazetteer_output": str(args.gazetteer_output) if args.gazetteer_output else None,
        }, indent=2))
        return 0
    except GazetteIngestError as error:
        print(f"GAZETTE INGEST ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
