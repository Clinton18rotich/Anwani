"""Scope-aware access facade for historical place queries."""
from __future__ import annotations

from datetime import date, datetime
from scripts.place_registry import PlaceRegistryError, Principal


PRIVATE_CLASSES = {"private_residential", "restricted_operational", "confidential_access"}


class PlaceHistoryService:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _require(principal: Principal, scope: str):
        if scope not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", f"Missing required scope: {scope}")

    @staticmethod
    def _validate_date(value, field):
        if not isinstance(value, date) or isinstance(value, datetime):
            raise PlaceRegistryError("INVALID_DATE", f"{field} must be a date.")
        return value

    @staticmethod
    def _private_allowed(principal, privacy_class):
        if privacy_class in PRIVATE_CLASSES and "places:private:read" not in principal.scopes:
            raise PlaceRegistryError(
                "PRIVATE_PLACE_ACCESS_DENIED",
                "This place requires explicit private-place permission.",
            )

    def get_as_of(self, principal: Principal, place_id: str, as_of_date: date, known_as_of=None):
        self._require(principal, "places:history:read")
        self._validate_date(as_of_date, "as_of_date")
        if known_as_of is not None and not isinstance(known_as_of, datetime):
            raise PlaceRegistryError("INVALID_DATE", "known_as_of must be a timestamp.")
        result = self.repository.get_as_of(place_id, as_of_date, known_as_of)
        if result is None:
            raise PlaceRegistryError("NOT_FOUND", "No place version is known for that date.")
        self._private_allowed(principal, result["privacy_class"])
        return result

    def timeline(self, principal: Principal, place_id: str):
        self._require(principal, "places:history:read")
        return self.repository.timeline(place_id)

    def search_name(self, principal: Principal, name: str, as_of_date: date, known_as_of=None, limit=20):
        self._require(principal, "places:search")
        self._validate_date(as_of_date, "as_of_date")
        if not isinstance(name, str) or not name.strip():
            raise PlaceRegistryError("INVALID_NAME", "A non-empty place name is required.")
        if known_as_of is not None and not isinstance(known_as_of, datetime):
            raise PlaceRegistryError("INVALID_DATE", "known_as_of must be a timestamp.")
        results = self.repository.search_name(name.strip(), as_of_date, known_as_of, limit)
        visible = []
        for result in results:
            if result["privacy_class"] not in PRIVATE_CLASSES or "places:private:read" in principal.scopes:
                visible.append(result)
        return {"matches": visible, "ambiguous": len(visible) > 1}
