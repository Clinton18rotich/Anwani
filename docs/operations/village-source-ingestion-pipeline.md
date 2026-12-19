# Gazette and village source ingestion pipeline

## Purpose

`scripts/gazette_village_ingest.py` converts a human-reviewed CSV extract from a Gazette notice, county register or permitted KNBS source into a non-authoritative JSON staging file.

It is deliberately not a web scraper or automatic PDF/OCR extractor. Gazette PDFs and scanned schedules can contain multi-column tables, amendments, footnotes and complex parent references. A human must verify each extracted row against the original page before staging it.

## Usage

Start from `data/staging/village-source-extract-template.csv`. Copy it to a working file outside the master dataset and populate one row per source record.

Example:

```sh
python scripts/gazette_village_ingest.py \
  --input /path/to/reviewed-village-extract.csv \
  --output /path/to/village-candidates.json
```

The input must include:
- Registered `source_id`.
- Unique source-specific `source_record_ref` (for example, notice number + page + schedule row).
- Explicit `record_classification`.
- Exact source spelling in `official_name`.
- Existing Anwani county ID.
- Gazette/source page reference.

Optional fields preserve notice number, publication/effective dates, parent references, table references, geometry reference and extraction notes.

## Output contract

The tool emits `STAGING_ONLY` candidates with deterministic candidate IDs derived from the source ID and source record reference. It preserves original spelling and source references.

It also:
- Flags missing national-village sub-location references.
- Flags missing county-village-unit ward references.
- Detects same-normalised-name candidates within the same county/classification.
- Rejects unknown counties, unregistered sources, duplicate source row references and invalid dates.
- Keeps national administrative villages, county-government village units, local settlements and census village references as distinct classifications.

## Non-negotiable safeguards

- No automatic name-based merge.
- No inferred village names or parent relationships.
- No automatic verification or production promotion.
- No household-level census data or identifiable homestead records.
- No public API exposure from staging files.
- No geometry is created from a name or a count.
- A Gazette notice, county law, KNBS crosswalk and community evidence remain distinct source types.

A candidate can move into a reviewed master release only through a separate human approval workflow after source authenticity, identity, classification, parentage, effective dates and redistribution rights have been reviewed. Geometry is reviewed independently.

## Current limitation

The pipeline does not yet download, OCR or parse PDFs. It does not have the source material or reuse permission needed to do so safely. Automated PDF extraction may be added later as an assistive step, but the original document page remains the evidence of record and every extracted field must be checked by a reviewer.


## National gazetteer observation output

The reviewed CSV extractor can now optionally emit a second, separate source-observation file compatible with `scripts/validate_national_gazetteer.py`:

```sh
python scripts/gazette_village_ingest.py \
  --input data/staging/reviewed-source-extract.csv \
  --output data/staging/reviewed-source-candidates.json \
  --gazetteer-output data/staging/reviewed-source-observations.json \
  --captured-at 2026-12-19T10:00:00Z \
  --privacy-assessment pending_review \
  --licence-assessment reference_only
```

The operator must explicitly supply capture time, privacy assessment and licence assessment. The converter preserves the original source name and classification, assigns the appropriate source namespace, and leaves `anwani_place_id` null. It does not create cross-source relationships or assert national coverage.

The supported source classes include national administrative villages, county village units, locally recognised settlements, census village references and census enumeration areas. Census enumeration areas remain a distinct census-cartography class and are never converted to village records.
