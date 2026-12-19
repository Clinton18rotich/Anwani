"""PostgreSQL repository adapter for Anwani place identities.

Requires a DB-API 2.0 PostgreSQL connection factory (for example psycopg).
The caller owns connection configuration, credentials, pooling and TLS.
Each mutating method uses one transaction. No raw private geometry is returned.
"""
from __future__ import annotations

import json
from typing import Callable


class PlacePersistenceError(RuntimeError):
    pass


class PostgresPlaceRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def create_place(self, place: dict) -> None:
        """Atomically insert identity, version 1, names and creation event."""
        version = place["version_record"]
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO kg_place.place_records
                        (place_id, created_by_principal_ref, current_version)
                    VALUES (%s, %s, 1)
                    """,
                    (place["place_id"], place["created_by_principal_ref"]),
                )
                cursor.execute(
                    """
                    INSERT INTO kg_place.place_record_versions (
                        place_id, version, place_class, lifecycle_status,
                        privacy_class, verification_status, verification_scope,
                        valid_from, valid_to, source_refs, recorded_at,
                        recorded_by_principal_ref
                    ) VALUES (
                        %s, 1, %s, %s, %s, %s, %s, %s, %s, %s::jsonb,
                        %s, %s
                    )
                    """,
                    (
                        place["place_id"], version["place_class"],
                        version["lifecycle_status"], version["privacy_class"],
                        version["verification_status"], version.get("verification_scope"),
                        version.get("valid_from"), version.get("valid_to"),
                        json.dumps(version.get("sources", [])), version["recorded_at"],
                        version["recorded_by_principal_ref"],
                    ),
                )
                for name in place["names"]:
                    cursor.execute(
                        """
                        INSERT INTO kg_place.place_names (
                            place_id, place_version, name_value, language_code,
                            name_type, source_ref, valid_from, valid_to
                        ) VALUES (%s, 1, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            place["place_id"], name["value"], name["language"],
                            name["name_type"], name.get("source_ref"),
                            name.get("valid_from"), name.get("valid_to"),
                        ),
                    )
                cursor.execute(
                    """
                    INSERT INTO kg_place.place_events (
                        place_id, place_version, event_type,
                        actor_principal_ref, reason_code, event_metadata,
                        occurred_at
                    ) VALUES (%s, 1, 'created', %s, 'candidate_created',
                              %s::jsonb, %s)
                    """,
                    (
                        place["place_id"], place["created_by_principal_ref"],
                        json.dumps({"initial_status": version["lifecycle_status"]}),
                        version["recorded_at"],
                    ),
                )

    def get_place(self, place_id: str) -> dict | None:
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT r.place_id, r.current_version, v.place_class,
                           v.lifecycle_status, v.privacy_class,
                           v.verification_status, v.verification_scope,
                           v.valid_from, v.valid_to, v.source_refs,
                           v.recorded_at
                      FROM kg_place.place_records AS r
                      JOIN kg_place.place_record_versions AS v
                        ON v.place_id = r.place_id
                       AND v.version = r.current_version
                     WHERE r.place_id = %s
                    """,
                    (place_id,),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                names_query = """
                    SELECT name_value, language_code, name_type, source_ref,
                           valid_from, valid_to
                      FROM kg_place.place_names
                     WHERE place_id = %s AND place_version = %s
                     ORDER BY name_id
                """
                cursor.execute(names_query, (place_id, row[1]))
                names = [
                    {
                        "value": item[0], "language": item[1],
                        "name_type": item[2], "source_ref": item[3],
                        "valid_from": item[4].isoformat() if item[4] else None,
                        "valid_to": item[5].isoformat() if item[5] else None,
                    }
                    for item in cursor.fetchall()
                ]
                sources = row[9]
                if isinstance(sources, str):
                    sources = json.loads(sources)
                return {
                    "place_id": row[0], "record_version": row[1],
                    "place_class": row[2], "lifecycle_status": row[3],
                    "privacy_class": row[4], "verification_status": row[5],
                    "verification_scope": row[6],
                    "valid_from": row[7].isoformat() if row[7] else None,
                    "valid_to": row[8].isoformat() if row[8] else None,
                    "sources": sources, "recorded_at": row[10].isoformat(),
                    "names": names,
                }
