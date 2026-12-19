"""PostgreSQL repository for append-only reviewer authority events."""
from __future__ import annotations
import json


class PostgresReviewerAuthorityRepository:
    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def append_grant(self, event):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.reviewer_authority_events (
                        event_id, event_type, principal_ref, role, issuer_ref,
                        grant_basis, source_refs, valid_from, valid_to,
                        mandate_ref, mandate_basis, recorded_at
                    ) VALUES (%s, 'grant', %s, %s, %s, %s, %s::jsonb,
                              %s, %s, %s, %s, %s)""",
                    (event["event_id"], event["principal_ref"], event["role"],
                     event["issuer_ref"], event["grant_basis"],
                     json.dumps(event.get("source_refs", [])),
                     event["valid_from"], event.get("valid_to"),
                     event.get("mandate_ref"), event.get("mandate_basis"),
                     event["recorded_at"]),
                )

    def append_revocation(self, event):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.reviewer_authority_events (
                        event_id, event_type, principal_ref, grant_event_id,
                        revoked_by, revocation_reason, recorded_at
                    ) VALUES (%s, 'revoke', %s, %s, %s, %s, %s)""",
                    (event["event_id"], event["principal_ref"],
                     event["grant_event_id"], event["revoked_by"],
                     event["reason"], event["recorded_at"]),
                )

    def list_events(self, principal_ref, limit=100):
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT event_id, event_type, principal_ref, role, issuer_ref,
                              grant_basis, source_refs, valid_from, valid_to,
                              mandate_ref, mandate_basis, grant_event_id,
                              revoked_by, revocation_reason, recorded_at
                         FROM kg_place.reviewer_authority_events
                        WHERE principal_ref = %s
                        ORDER BY recorded_at, event_id
                        LIMIT %s""",
                    (principal_ref, limit),
                )
                rows = cursor.fetchall()
        keys = ("event_id", "event_type", "principal_ref", "role", "issuer_ref",
                "grant_basis", "source_refs", "valid_from", "valid_to",
                "mandate_ref", "mandate_basis", "grant_event_id", "revoked_by",
                "revocation_reason", "recorded_at")
        return [dict(zip(keys, row)) for row in rows]
