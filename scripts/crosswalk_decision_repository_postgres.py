"""PostgreSQL persistence for crosswalk decision events.

The migration remains DRAFT. The caller must validate registered sources and
authenticate reviewer authority before calling append_decision().
"""
from __future__ import annotations
import json
from typing import Callable


class CrosswalkDecisionPersistenceError(RuntimeError):
    pass


class PostgresCrosswalkDecisionRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def append_decision(self, event: dict) -> None:
        """Append one validated event; database trigger serialises per-relationship time."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.crosswalk_decision_events (
                        decision_id, relationship_id,
                        from_source_ref, from_record_ref,
                        to_source_ref, to_record_ref,
                        relationship_type, decision, resulting_status,
                        reviewer_principal_ref, reviewer_role, reason,
                        evidence_refs, valid_from, valid_to, recorded_at,
                        authority_basis, supersedes_decision_id
                    ) VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                        %s::jsonb,%s,%s,%s,%s,%s
                    )""",
                    (
                        event["decision_id"], event["relationship_id"],
                        event["from_source_ref"], event["from_record_ref"],
                        event["to_source_ref"], event["to_record_ref"],
                        event["relationship_type"], event["decision"],
                        event["resulting_status"], event["reviewer_ref"],
                        event["reviewer_role"], event["reason"],
                        json.dumps(event["evidence_refs"]), event.get("valid_from"),
                        event.get("valid_to"), event["recorded_at"],
                        event.get("authority_basis"), event.get("supersedes_decision_id"),
                    ),
                )

    def list_decisions(self, relationship_id: str, limit: int = 100) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT decision_id, relationship_id,
                              from_source_ref, from_record_ref,
                              to_source_ref, to_record_ref,
                              relationship_type, decision, resulting_status,
                              reviewer_principal_ref, reviewer_role, reason,
                              evidence_refs, valid_from, valid_to, recorded_at,
                              authority_basis, supersedes_decision_id
                         FROM kg_place.crosswalk_decision_events
                        WHERE relationship_id = %s
                        ORDER BY recorded_at, decision_id
                        LIMIT %s""",
                    (relationship_id, limit),
                )
                rows = cursor.fetchall()
        keys = (
            "decision_id", "relationship_id", "from_source_ref", "from_record_ref",
            "to_source_ref", "to_record_ref", "relationship_type", "decision",
            "resulting_status", "reviewer_ref", "reviewer_role", "reason",
            "evidence_refs", "valid_from", "valid_to", "recorded_at",
            "authority_basis", "supersedes_decision_id",
        )
        return [dict(zip(keys, row)) for row in rows]
