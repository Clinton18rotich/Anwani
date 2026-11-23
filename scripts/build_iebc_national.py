#!/usr/bin/env python3

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SOURCE_MANIFEST = ROOT / "data/staging/bomet/electoral/manifest.json"
SOURCE_REGISTER = ROOT / "data/metadata/sources.json"
EXCEPTION_REGISTER = ROOT / "data/metadata/exceptions.json"

OUT_DIR = ROOT / "data/staging/iebc/2026_4491/national"
CSV_PATH = OUT_DIR / "iebc_2026_4491_national.csv"
MANIFEST_PATH = OUT_DIR / "manifest.json"

EXPECTED_RECORDS = 30619
EXPECTED_COUNTIES = 47
EXPECTED_CONSTITUENCIES = 290
EXPECTED_CAW_ASSIGNMENTS = 1450

PATTERN = re.compile(
    r"^\s*(\d{3})\s+([A-Z][A-Z /&.'’-]+?)\s+"
    r"(\d{3})\s+(.+?)\s+(\d{4})\s+(.+?)\s+"
    r"(\d{3})\s+(.+?)\s*$",
    re.MULTILINE
)

PAGE_PATTERN = re.compile(r"\bPage\s+(\d+)\s+of\s+(\d+)")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message):
    raise ValueError(message)


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "--build":
        fail("Usage: python scripts/build_iebc_national.py --build")

    if CSV_PATH.exists() or MANIFEST_PATH.exists():
        fail("OUTPUT ALREADY EXISTS: refusing to overwrite national files")

    manifest = read_json(SOURCE_MANIFEST)
    source_register = read_json(SOURCE_REGISTER)
    exception_register = read_json(EXCEPTION_REGISTER)

    artifacts = manifest["artifacts"]
    source_path = ROOT / artifacts["full_text"]["path"]
    pdf_path = ROOT / artifacts["original_pdf"]["path"]

    for label, path, expected in [
        ("FULL TEXT", source_path, artifacts["full_text"]["sha256"]),
        ("ORIGINAL PDF", pdf_path, artifacts["original_pdf"]["sha256"]),
    ]:
        if not path.is_file() or sha256(path) != expected:
            fail(f"{label} missing or checksum mismatch")

    sources = (
        source_register if isinstance(source_register, list)
        else source_register.get("sources", [])
    )
    matches = [s for s in sources if s.get("source_id") == "SRC-007"]

    if len(matches) != 1:
        fail("SRC-007 must have exactly one source-register entry")

    source = matches[0]
    if source.get("verification_status") != "document_content_verified":
        fail("SRC-007 is not document-content verified")

    if manifest.get("registered_source_id") != "SRC-007":
        fail("Source manifest does not reference SRC-007")

    exceptions = exception_register["exceptions"]
    exc_matches = [e for e in exceptions if e.get("exception_id") == "EXC-001"]

    if len(exc_matches) != 1:
        fail("EXC-001 must exist exactly once")

    exc = exc_matches[0]
    if exc.get("status") != "open":
        fail("EXC-001 status changed; review before building")

    if exc.get("evidence", {}).get("source_id") != "SRC-007":
        fail("EXC-001 evidence source mismatch")

    scope = exc["scope"]
    exception_key = (
        scope["county_code"],
        scope["constituency_code"],
        scope["caw_code"],
    )

    expected_exception_centres = {
        (item["caw_name"], code)
        for item in exc["published_identities"]
        for code in item["registration_centre_codes_observed"]
    }

    text = source_path.read_text(encoding="utf-8")
    pages = text.split("\f")

    rows = []
    county_names = {}
    constituency_names = {}
    caw_names = defaultdict(set)
    caw_assignments = set()
    centre_keys = Counter()
    page_counts = Counter()
    exception_observations = set()

    for pdf_page, page in enumerate(pages, 1):
        matches = PATTERN.findall(page)
        if not matches:
            continue

        page_match = PAGE_PATTERN.search(page)
        if not page_match:
            fail(f"Printed page number missing on PDF page {pdf_page}")

        printed_page = int(page_match.group(1))
        printed_total = int(page_match.group(2))

        if pdf_page != printed_page + 2 or printed_total != 234:
            fail(f"Page mapping or page total mismatch on PDF page {pdf_page}")

        for position, item in enumerate(matches, 1):
            (
                county_code, county_name,
                constituency_code, constituency_name,
                caw_code, caw_name,
                centre_code, centre_name,
            ) = item

            values = [
                county_code, county_name,
                constituency_code, constituency_name,
                caw_code, caw_name, centre_code, centre_name,
            ]

            if any(value != value.strip() for value in values):
                fail(f"Unexpected whitespace on PDF page {pdf_page}")

            if not centre_name:
                fail(f"Empty centre name on PDF page {pdf_page}")

            if county_code in county_names and county_names[county_code] != county_name:
                fail(f"County name conflict: {county_code}")
            county_names[county_code] = county_name

            constituency_key = (county_code, constituency_code)
            if (
                constituency_key in constituency_names
                and constituency_names[constituency_key] != constituency_name
            ):
                fail(f"Constituency name conflict: {constituency_key}")
            constituency_names[constituency_key] = constituency_name

            caw_key = (county_code, constituency_code, caw_code)
            caw_names[caw_key].add(caw_name)
            caw_assignments.add(caw_key)

            centre_key = (*caw_key, centre_code)
            centre_keys[centre_key] += 1

            exception_id = ""
            if caw_key == exception_key:
                exception_id = "EXC-001"
                exception_observations.add((caw_name, centre_code))

            rows.append({
                "record_id": f"IEBC4491-P{pdf_page:03d}-R{position:03d}",
                "county_code": county_code,
                "county_name": county_name,
                "constituency_code": constituency_code,
                "constituency_name": constituency_name,
                "caw_code": caw_code,
                "caw_name": caw_name,
                "registration_centre_code": centre_code,
                "registration_centre_name": centre_name,
                "source_id": "SRC-007",
                "source_pdf_page": pdf_page,
                "source_printed_page": printed_page,
                "source_page_record_number": position,
                "exception_id": exception_id,
            })

            page_counts[pdf_page] += 1

    if len(rows) != EXPECTED_RECORDS:
        fail(f"Record count mismatch: {len(rows)}")

    if len(county_names) != EXPECTED_COUNTIES:
        fail("County count mismatch")

    if set(county_names) != {f"{n:03d}" for n in range(1, 48)}:
        fail("County code coverage is not exactly 001–047")

    if len(constituency_names) != EXPECTED_CONSTITUENCIES:
        fail("Constituency count mismatch")

    if len(caw_assignments) != EXPECTED_CAW_ASSIGNMENTS:
        fail("CAW assignment count mismatch")

    if len(page_counts) != 234 or sum(page_counts.values()) != EXPECTED_RECORDS:
        fail("Record-bearing page totals do not reconcile")

    if exception_observations != expected_exception_centres:
        fail("EXC-001 centre codes or published names do not match exception register")

    expected_duplicates = {("019", "099", "0493", "001"): 2}
    actual_duplicates = {
        key: count for key, count in centre_keys.items() if count > 1
    }
    if actual_duplicates != expected_duplicates:
        fail(f"Unexpected duplicate centre keys: {actual_duplicates}")

    columns = [
        "record_id",
        "county_code",
        "county_name",
        "constituency_code",
        "constituency_name",
        "caw_code",
        "caw_name",
        "registration_centre_code",
        "registration_centre_name",
        "source_id",
        "source_pdf_page",
        "source_printed_page",
        "source_page_record_number",
        "exception_id",
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with CSV_PATH.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    csv_hash = sha256(CSV_PATH)

    output_manifest = {
        "manifest_version": "1.0",
        "dataset": "KenyaGeo",
        "dataset_id": "IEBC_GAZETTE_2026_4491_NATIONAL",
        "created_date": "2026-11-09",
        "registered_source_id": "SRC-007",
        "source_document": manifest["source_document"],
        "artifacts": {
            "original_pdf": {
                "path": artifacts["original_pdf"]["path"],
                "sha256": artifacts["original_pdf"]["sha256"],
            },
            "full_text": {
                "path": artifacts["full_text"]["path"],
                "sha256": artifacts["full_text"]["sha256"],
            },
            "national_csv": {
                "path": str(CSV_PATH.relative_to(ROOT)),
                "sha256": csv_hash,
            },
        },
        "extraction": {
            "method": "pdftotext -layout followed by page-scoped regex extraction",
            "record_count": len(rows),
            "county_count": len(county_names),
            "constituency_count": len(constituency_names),
            "caw_code_assignments": len(caw_assignments),
            "record_bearing_pdf_pages": len(page_counts),
            "pdf_to_printed_page_offset": 2,
            "record_id_method": "source document identifier plus PDF page and record position within page",
            "source_page_record_number": "One-based position of the record within its PDF text page.",
        },
        "exceptions": {
            "referenced_exception_ids": ["EXC-001"],
            "EXC-001_records": len(exception_observations),
            "policy": "Published source values preserved; no automatic correction.",
        },
        "interpretation_and_limitations": [
            "Records represent IEBC voter-registration centres, not villages or settlements.",
            "CAW labels are preserved as published and do not independently establish legal ward boundaries.",
            "This extraction contains no boundary geometry or coordinates.",
            "Documentary extraction integrity does not establish legal or geographical boundary validity.",
            "The national CSV is staged documentary data, not approved master geographical data.",
        ],
        "validation": {
            "source_checksums_verified": True,
            "source_register_verified": True,
            "exception_register_verified": True,
            "pdf_printed_page_mapping_verified": True,
            "record_count_verified": True,
            "county_coverage_verified": True,
            "constituency_count_verified": True,
            "caw_assignment_count_verified": True,
            "exception_centres_verified": True,
            "expected_duplicate_preserved": True,
            "database_changes": False,
        },
    }

    with MANIFEST_PATH.open("x", encoding="utf-8") as handle:
        json.dump(output_manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    print("NATIONAL IEBC BUILD: PASS")
    print("CSV RECORDS:", len(rows))
    print("COUNTIES:", len(county_names))
    print("CONSTITUENCIES:", len(constituency_names))
    print("CAW ASSIGNMENTS:", len(caw_assignments))
    print("EXC-001 RECORDS:", len(exception_observations))
    print("CSV SHA256:", csv_hash)
    print("CSV:", CSV_PATH.relative_to(ROOT))
    print("MANIFEST:", MANIFEST_PATH.relative_to(ROOT))
    print("DATABASE CHANGES: NONE")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("RESULT: FAIL")
        print("REASON:", error)
        sys.exit(1)
