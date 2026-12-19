"""Historical predecessor/successor event queries for Anwani."""
from __future__ import annotations

import json
from typing import Callable


class HistoricalEventQueryRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    @staticmethod
    def _json(value):
        return json.loads(value) if isinstance(value, str) else value

    def events_for_place(self, place_id: str, as_of_date=None, known_as_of=None,
                         include_non_authoritative=True, limit=100):
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        statuses = (
            ["candidate", "corroborated", "authoritatively_confirmed", "disputed",
             "rejected", "superseded"]
            if include_non_authoritative else ["authoritatively_confirmed"]
        )
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT event_id, event_type, subject_place_ids, successor_place_ids,
                              valid_from, valid_to, recorded_at, status, evidence_refs,
                              relationship_note, review_role, reviewed_at
                         FROM kg_place.historical_place_events
                        WHERE (subject_place_ids @> %s::jsonb OR successor_place_ids @> %s::jsonb)
                          AND (%s IS NULL OR valid_from <= %s)
                          AND (%s IS NULL OR valid_to IS NULL OR valid_to >= %s)
                          AND (%s IS NULL OR recorded_at <= %s)
                          AND status = ANY(%s)
                        ORDER BY valid_from, recorded_at, event_id
                        LIMIT %s""",
                    (json.dumps([place_id]), json.dumps([place_id]),
                     as_of_date, as_of_date, as_of_date, as_of_date,
                     known_as_of, known_as_of, statuses, limit),
                )
                return [
                    {"event_id": row[0], "event_type": row[1],
                     "subject_place_ids": self._json(row[2]),
                     "successor_place_ids": self._json(row[3]),
                     "valid_from": row[4].isoformat(),
                     "valid_to": row[5].isoformat() if row[5] else None,
                     "recorded_at": row[6].isoformat(), "status": row[7],
                     "evidence_refs": self._json(row[8]), "relationship_note": row[9],
                     "review_role": row[10],
                     "reviewed_at": row[11].isoformat() if row[11] else None}
                    for row in cursor.fetchall()
                ]
