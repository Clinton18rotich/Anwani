"""Parameterised PostgreSQL repository for Anwani Evidence Vault metadata."""
from __future__ import annotations
import json
from uuid import uuid4


class PostgresEvidenceVaultRepository:
    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def register(self, item):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.evidence_objects (
                        evidence_id,evidence_type,title,source_ref,source_record_ref,
                        sha256,media_type,byte_size,storage_ref,privacy_class,
                        licence_status,initial_status,captured_at,submitted_by,
                        evidence_location,valid_from,valid_to,supersedes_evidence_id
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (item["evidence_id"],item["evidence_type"],item["title"],
                     item["source_ref"],item["source_record_ref"],item["sha256"],
                     item["media_type"],item["byte_size"],item["storage_ref"],
                     item["privacy_class"],item["licence_status"],item["status"],
                     item["captured_at"],item["submitted_by"],item["evidence_location"],
                     item.get("valid_from"),item.get("valid_to"),
                     item.get("supersedes_evidence_id")),
                )

    def append_event(self, event):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.evidence_events (
                        event_id,evidence_id,event_type,resulting_status,
                        actor_principal_ref,purpose,reason,access_grant_ref,
                        recorded_at,event_metadata
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)""",
                    (event["event_id"],event["evidence_id"],event["event_type"],
                     event.get("resulting_status"),event["actor_principal_ref"],
                     event["purpose"],event.get("reason"),event.get("access_grant_ref"),
                     event["recorded_at"],json.dumps(event.get("event_metadata",{}))),
                )

    def record_event(self, evidence_id, event_type, actor_ref, purpose,
                     recorded_at, metadata=None, reason=None):
        self.append_event({
            "event_id":"AEVE-"+uuid4().hex,
            "evidence_id":evidence_id,
            "event_type":event_type,
            "actor_principal_ref":actor_ref,
            "purpose":purpose,
            "reason":reason,
            "recorded_at":recorded_at,
            "event_metadata":metadata or {},
        })

    def record_review(self, evidence_id, status, reviewer_ref, reason, recorded_at):
        if status not in {"reviewed","accepted","disputed","rejected","superseded"}:
            raise ValueError("invalid review status")
        self.append_event({
            "event_id":"AEVE-"+uuid4().hex,
            "evidence_id":evidence_id,
            "event_type":"status_changed",
            "resulting_status":status,
            "actor_principal_ref":reviewer_ref,
            "purpose":"Evidence review status decision.",
            "reason":reason,
            "recorded_at":recorded_at,
            "event_metadata":{},
        })

    def list_events(self, evidence_id, limit=100):
        if not isinstance(limit,int) or isinstance(limit,bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500")
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT event_id,evidence_id,event_type,resulting_status,
                              actor_principal_ref,purpose,reason,access_grant_ref,
                              recorded_at,event_metadata
                         FROM kg_place.evidence_events
                        WHERE evidence_id=%s
                        ORDER BY recorded_at,event_id LIMIT %s""",
                    (evidence_id,limit),
                )
                rows=cursor.fetchall()
        keys=("event_id","evidence_id","event_type","resulting_status",
              "actor_principal_ref","purpose","reason","access_grant_ref",
              "recorded_at","event_metadata")
        return [dict(zip(keys,row)) for row in rows]
