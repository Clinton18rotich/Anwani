# National Gazetteer Search

**Status:** Read-only search foundation over explicitly supplied source observations. Not a deployed public API.

## Search behavior

`scripts/national_gazetteer_search.py` searches source-preserved names and explicitly supplied aliases. It normalises Unicode, case, accents, punctuation and whitespace for the search key only. It supports exact, prefix and substring matches, ranked in that order. It does not use fuzzy matching, geocoding, coordinates or name-based identity resolution.

Every result retains its original source ID, source record reference, source namespace, classification, source name, status and other supplied provenance. Identical names from separate sources remain separate results.

## Filters

Callers may filter by source namespace, record classification and source status. Results are bounded to 1–100 per page-sized request and report total matches and whether more results exist. The current implementation is an in-memory domain component; cursor pagination and database indexing belong to the API/persistence layer.

## Namespace safeguards

The service does not convert census enumeration areas into villages, county village units into national administrative villages, or operational staffing areas into legal administrative geography. It returns the original classification unchanged.

## Search-only normalisation

Normalised strings are ephemeral search keys. The original source spelling is never rewritten. Aliases must be explicitly supplied and are not invented from phonetic similarity or spelling heuristics.

## Privacy and licensing

The search component does not independently publish or authorise source data. Production callers must filter records according to source licence, privacy review, publication status and caller permissions before constructing the search index. Household names, personal household coordinates, private access instructions and restricted records must not be indexed into a public search service.

## Current data coverage

The national historical gazetteer staging registry currently contains zero source records. Search over that registry therefore returns no geographic results. Test fixtures demonstrate behavior only and are not Kenyan gazetteer data. This module does not claim national coverage, verified village data, or a live search API.
