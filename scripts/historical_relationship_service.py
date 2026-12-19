"""Scope-aware historical predecessor/successor lookup; never redirects destinations."""
from __future__ import annotations

from datetime import date, datetime
from scripts.place_registry import PLACE_ID_RE, PlaceRegistryError, Principal


class HistoricalRelationshipService:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _require(principal, scope):
        if scope not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", f"Missing required scope: {scope}")

    def history_for_place(self, principal: Principal, place_id: str, as_of_date=None,
                          known_as_of=None, include_non_authoritative=True, limit=100):
        self._require(principal, "places:history:read")
        if not isinstance(place_id, str) or not PLACE_ID_RE.fullmatch(place_id):
            raise PlaceRegistryError("INVALID_PLACE_ID", "A valid permanent Anwani place ID is required.")
        if as_of_date is not None and (not isinstance(as_of_date, date) or isinstance(as_of_date, datetime)):
            raise PlaceRegistryError("INVALID_DATE", "as_of_date must be a calendar date.")
        if known_as_of is not None and not isinstance(known_as_of, datetime):
            raise PlaceRegistryError("INVALID_DATE", "known_as_of must be a timestamp.")
        try:
            events = self.repository.events_for_place(
                place_id, as_of_date, known_as_of, include_non_authoritative, limit
            )
        except ValueError as exc:
            raise PlaceRegistryError("INVALID_LIMIT", str(exc)) from exc

        related = []
        for event in events:
            subjects = event["subject_place_ids"]
            successors = event["successor_place_ids"]
            if place_id in subjects and place_id in successors:
                direction = "same_identity"
                related_ids = [item for item in successors if item != place_id]
            elif place_id in subjects:
                direction = "predecessor"
                related_ids = successors
            else:
                direction = "successor"
                related_ids = subjects
            related.append({
                **event,
                "direction_from_requested_place": direction,
                "related_place_ids": related_ids,
                "is_authoritatively_confirmed": event["status"] == "authoritatively_confirmed",
            })
        return {
            "place_id": place_id,
            "events": related,
            "historical_relations": related,
            "destination_redirected": False,
            "warning": (
                "Historical relationships are evidence records, not proof that a related place "
                "is the current destination. Confirm the current destination separately."
            ),
        }
