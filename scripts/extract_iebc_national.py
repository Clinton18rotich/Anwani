#!/usr/bin/env python3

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

EXPECTED_RECORDS = 30619
EXPECTED_COUNTIES = 47
EXPECTED_CONSTITUENCIES = 290
EXPECTED_EXCEPTIONS = {"EXC-001": 12}

PATTERN = re.compile(
    r"^\s*(\d{3})\s+([A-Z][A-Z /&.'’-]+?)\s+"
    r"(\d{3})\s+(.+?)\s+(\d{4})\s+(.+?)\s+"
    r"(\d{3})\s+(.+?)\s*$",
    re.MULTILINE
)

PRINTED_PAGE_PATTERN = re.compile(
    r"\bPage\s+(\d+)\s+of\s+(\d+)"
)


def load_json(path):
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
    if len(sys.argv) != 2 or sys.argv[1] != "--check":
        fail("Validation-only usage: python scripts/extract_iebc_national.py --check")

    manifest = load_json(SOURCE_MANIFEST)
    sources_data = load_json(SOURCE_REGISTER)
    exceptions_data = load_json(EXCEPTION_REGISTER)

    artifacts = manifest["artifacts"]

    source_path = ROOT / artifacts["full_text"]["path"]
    pdf_path = ROOT / artifacts["original_pdf"]["path"]

    for label, path, expected_hash in [
        ("FULL TEXT", source_path, artifacts["full_text"]["sha256"]),
        ("ORIGINAL PDF", pdf_path, artifacts["original_pdf"]["sha256"]),
    ]:
        if not path.is_file():
            fail(f"{label} FILE MISSING: {path}")
        actual_hash = sha256(path)
        if actual_hash != expected_hash:
            fail(f"{label} CHECKSUM MISMATCH")

    sources = (
        sources_data if isinstance(sources_data, list)
        else sources_data.get("sources", [])
    )

    source_matches = [
        item for item in sources
        if item.get("source_id") == "SRC-007"
    ]

    if len(source_matches) != 1:
        fail("SRC-007 must have exactly one source-register entry")

    registered_source = source_matches[0]

    if registered_source.get("verification_status") != "document_content_verified":
        fail("SRC-007 document content is not verified")

    if manifest.get("registered_source_id") != "SRC-007":
        fail("Source manifest does not reference SRC-007")

    text = source_path.read_text(encoding="utf-8")
    pages = text.split("\f")

    county_names = {}
    constituency_names = {}
    caw_names = defaultdict(set)
    county_counts = Counter()
    page_counts = Counter()
    records = []
    exception_counts = Counter()
    centre_keys = Counter()

    exceptions = exceptions_data["exceptions"]

    exception_map = {}
    for exception in exceptions:
        scope = exception["scope"]
        key = (
            scope["county_code"],
            scope["constituency_code"],
            scope["caw_code"],
        )
        exception_map[key] = exception

    for pdf_page, page in enumerate(pages, 1):
        matches = PATTERN.findall(page)

        if not matches:
            continue

        printed_match = PRINTED_PAGE_PATTERN.search(page)
        if not printed_match:
            fail(f"Printed page number missing on PDF page {pdf_page}")

        printed_page = int(printed_match.group(1))
        printed_total = int(printed_match.group(2))

        if pdf_page != printed_page + 2:
            fail(f"PDF/printed page mapping mismatch on PDF page {pdf_page}")

        for position, match in enumerate(matches, 1):
            (
                county_code, county_name,
                constituency_code, constituency_name,
                caw_code, caw_name,
                centre_code, centre_name,
            ) = match

            values = [
                county_code, county_name,
                constituency_code, constituency_name,
                caw_code, caw_name,
                centre_code, centre_name,
            ]

            if any(value != value.strip() for value in values):
                fail(f"Unexpected surrounding whitespace on PDF page {pdf_page}")

            if not centre_name:
                fail(f"Empty registration-centre name on PDF page {pdf_page}")

            county_identity = county_names.setdefault(county_code, county_name)
            if county_identity != county_name:
                fail(f"County name conflict: {county_code}")

            constituency_key = (county_code, constituency_code)
            constituency_identity = constituency_names.setdefault(
                constituency_key, constituency_name
            )
            if constituency_identity != constituency_name:
                fail(f"Constituency name conflict: {constituency_key}")

            caw_key = (county_code, constituency_code, caw_code)
            caw_names[caw_key].add(caw_name)

            centre_key = (
                county_code, constituency_code,
                caw_code, centre_code
            )
            centre_keys[centre_key] += 1

            exception = exception_map.get(caw_key)
            exception_id = exception["exception_id"] if exception else None

            if exception:
                exception_counts[exception_id] += 1

            records.append({
                "pdf_page": pdf_page,
                "printed_page": printed_page,
                "page_record_number": position,
                "county_code": county_code,
                "county_name": county_name,
                "constituency_code": constituency_code,
                "constituency_name": constituency_name,
                "caw_code": caw_code,
                "caw_name": caw_name,
                "centre_code": centre_code,
                "centre_name": centre_name,
                "exception_id": exception_id,
            })

            county_counts[(county_code, county_name)] += 1
            page_counts[pdf_page] += 1

        if printed_total != 234:
            fail(f"Unexpected printed page total on PDF page {pdf_page}")

    if len(records) != EXPECTED_RECORDS:
        fail(f"Record count mismatch: {len(records)}")

    if len(county_names) != EXPECTED_COUNTIES:
        fail(f"County count mismatch: {len(county_names)}")

    expected_codes = {f"{number:03d}" for number in range(1, 48)}
    if set(county_names) != expected_codes:
        fail("County code coverage is not exactly 001–047")

    if len(constituency_names) != EXPECTED_CONSTITUENCIES:
        fail(f"Constituency count mismatch: {len(constituency_names)}")

    if len(page_counts) != 234:
        fail(f"Record-bearing page count mismatch: {len(page_counts)}")

    if sum(page_counts.values()) != EXPECTED_RECORDS:
        fail("Page totals do not reconcile with national record count")

    observed_exceptions = dict(exception_counts)
    if observed_exceptions != EXPECTED_EXCEPTIONS:
        fail(f"Exception record count mismatch: {observed_exceptions}")

    for exception in exceptions:
        scope = exception["scope"]
        key = (
            scope["county_code"],
            scope["constituency_code"],
            scope["caw_code"],
        )

        if exception["exception_id"] == "EXC-001":
            observed_names = caw_names.get(key, set())
            expected_names = {
                item["caw_name"]
                for item in exception["published_identities"]
            }

            if observed_names != expected_names:
                fail("EXC-001 published CAW names do not match source")

    duplicate_keys = {
        key: count
        for key, count in centre_keys.items()
        if count > 1
    }

    expected_duplicate = {
        ("019", "099", "0493", "001"): 2
    }

    if duplicate_keys != expected_duplicate:
        fail(f"Unexpected duplicate centre keys: {duplicate_keys}")

    print("NATIONAL IEBC EXTRACTION VALIDATION")
    print("----------------------------------")
    print("SOURCE CHECKSUMS: PASS")
    print("SOURCE REGISTER: PASS")
    print("PDF/PRINTED PAGE MAPPING: PASS")
    print("RECORDS:", len(records))
    print("COUNTIES:", len(county_names))
    print("CONSTITUENCIES:", len(constituency_names))
    print("RECORD-BEARING PAGES:", len(page_counts))
    print("EXCEPTION RECORDS:", observed_exceptions)
    print("DUPLICATE SOURCE KEYS:", len(duplicate_keys))
    print("COUNTY RECORD TOTAL:", sum(county_counts.values()))
    print("DATABASE CHANGES: NONE")
    print("OUTPUT FILES CREATED: NONE")
    print("\nRESULT: PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("RESULT: FAIL")
        print("REASON:", error)
        sys.exit(1)
