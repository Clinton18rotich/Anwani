"""Append-only PostgreSQL persistence for historical place identity events."""
from __future__ import annotations

import json
from typing import Callable


class HistoricalEventPersistenceError(RuntimeError):
    pass


class PostgresHistoricalEventRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def append_event(self, event: dict) -> None:
        """Persist one already-validated event; the database enforces identity references."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.historical_place_events (
                           event_id, event_type, subject_place_ids, successor_place_ids,
                           valid_from, valid_to, recorded_at, status, evidence_refs,
                           relationship_note, review_role, reviewed_at
                       ) VALUES (
                           %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s,
                           %s::jsonb, %s, %s, %s
                       )""",
                    (
                        event["event_id"], event["event_type"],
                        json.dumps(event["subject_place_ids"]),
                        json.dumps(event.get("successor_place_ids", [])),
                        event["valid_from"], event.get("valid_to"),
                        event["recorded_at"], event["status"],
                        json.dumps(event["evidence_refs"]),
                        event["relationship_note"], event.get("review_role"),
                        event.get("reviewed_at"),
                    ),
                )
