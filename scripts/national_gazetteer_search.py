"""Conservative search across staged Anwani gazetteer source observations.

Search is discovery only: it never assigns identity, merges namespaces, or
creates crosswalk relationships. Matching is exact, prefix, or substring
against source-preserved names and explicitly supplied aliases.
"""
from __future__ import annotations

import json
import re
import unicodedata
from copy import deepcopy
from pathlib import Path


class GazetteerSearchError(ValueError):
    pass


def normalise_search_text(value):
    if not isinstance(value, str):
        raise GazetteerSearchError("search text must be a string")
    value = unicodedata.normalize("NFKC", value).casefold()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


class NationalGazetteerSearch:
    def __init__(self, records):
        if not isinstance(records, list):
            raise GazetteerSearchError("records must be an array")
        self._records = []
        seen = set()
        for index, raw in enumerate(records):
            if not isinstance(raw, dict):
                raise GazetteerSearchError(f"records[{index}] must be an object")
            source_ref = raw.get("source_ref")
            record_ref = raw.get("source_record_ref")
            name = raw.get("source_name")
            namespace = raw.get("source_namespace")
            classification = raw.get("record_classification")
            if not all(isinstance(v, str) and v.strip() for v in (source_ref, record_ref, name, namespace, classification)):
                raise GazetteerSearchError(f"records[{index}] requires source identifiers, name, namespace and classification")
            key = (source_ref, record_ref)
            if key in seen:
                raise GazetteerSearchError("duplicate source-scoped record reference")
            seen.add(key)
            aliases = raw.get("aliases", [])
            if not isinstance(aliases, list) or any(not isinstance(a, str) or not a.strip() for a in aliases):
                raise GazetteerSearchError(f"records[{index}].aliases must be non-empty strings")
            item = deepcopy(raw)
            item["_search_names"] = [(name, "source_name")] + [(alias, "alias") for alias in aliases]
            item["_normalised_names"] = [(normalise_search_text(n), kind, n) for n, kind in item["_search_names"]]
            self._records.append(item)

    @classmethod
    def from_registry_file(cls, path):
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise GazetteerSearchError(f"cannot load gazetteer registry: {exc}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise GazetteerSearchError("registry must contain a records array")
        return cls(payload["records"])

    def search(self, query, *, namespaces=None, classifications=None, statuses=None, limit=25):
        normalised = normalise_search_text(query)
        if not normalised:
            raise GazetteerSearchError("query must contain searchable characters")
        if len(normalised) > 120:
            raise GazetteerSearchError("query exceeds 120 characters")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise GazetteerSearchError("limit must be an integer between 1 and 100")

        def filter_values(values, field):
            if values is None:
                return None
            if not isinstance(values, (list, tuple, set)) or not values:
                raise GazetteerSearchError(f"{field} must be a non-empty list when supplied")
            if any(not isinstance(v, str) or not v.strip() for v in values):
                raise GazetteerSearchError(f"{field} values must be non-empty strings")
            return set(values)

        namespace_filter = filter_values(namespaces, "namespaces")
        class_filter = filter_values(classifications, "classifications")
        status_filter = filter_values(statuses, "statuses")
        hits = []
        for record in self._records:
            if namespace_filter and record["source_namespace"] not in namespace_filter:
                continue
            if class_filter and record["record_classification"] not in class_filter:
                continue
            if status_filter and record.get("source_status") not in status_filter:
                continue
            best = None
            for candidate, kind, original in record["_normalised_names"]:
                if candidate == normalised:
                    rank = 0
                    match_type = "exact"
                elif candidate.startswith(normalised):
                    rank = 1
                    match_type = "prefix"
                elif normalised in candidate:
                    rank = 2
                    match_type = "substring"
                else:
                    continue
                choice = (rank, kind != "source_name", len(candidate), original, match_type)
                if best is None or choice < best:
                    best = choice
            if best is None:
                continue
            public_record = {k: deepcopy(v) for k, v in record.items() if not k.startswith("_")}
            hits.append((best, public_record))
        hits.sort(key=lambda item: (
            item[0][0], item[0][1], item[0][2],
            item[1]["source_name"].casefold(),
            item[1]["source_ref"], item[1]["source_record_ref"],
        ))
        results = []
        for match, record in hits[:limit]:
            results.append({
                "source_record": record,
                "match": {"type": match[4], "matched_name": match[3]},
                "identity_assigned": False,
                "crosswalk_inferred": False,
            })
        return {
            "query": query,
            "normalised_query": normalised,
            "result_count": len(results),
            "total_matches": len(hits),
            "has_more": len(hits) > limit,
            "results": results,
            "search_method": "unicode_normalised_exact_prefix_substring",
            "fuzzy_matching_used": False,
            "identity_inferred": False,
            "namespaces_merged": False,
            "registry_record_count": len(self._records),
            "national_coverage_claimed": False,
        }
