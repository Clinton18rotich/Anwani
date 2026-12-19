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


class PlaceVersionConflict(PlacePersistenceError):
    pass


class PostgresPlaceRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    @staticmethod
    def _insert_place(cursor, place: dict) -> None:
        """Insert the canonical place and its initial immutable evidence."""
        version = place["version_record"]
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
                actor_principal_ref, reason_code, event_metadata, occurred_at
            ) VALUES (%s, 1, 'created', %s, 'candidate_created', %s::jsonb, %s)
            """,
            (
                place["place_id"], place["created_by_principal_ref"],
                json.dumps({"initial_status": version["lifecycle_status"]}),
                version["recorded_at"],
            ),
        )

    def create_place(self, place: dict) -> None:
        """Atomically insert identity, version 1, names and creation event."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                self._insert_place(cursor, place)

    def create_place_idempotent(
        self, client_id: str, idempotency_key: str, request_sha256: str, place: dict
    ) -> str:
        """Create once per client/key; retries return the original permanent ID.

        A transaction-scoped advisory lock serialises concurrent requests sharing
        a client/key. The request digest prevents a key being reused for a
        different payload. All writes, including the idempotency record, commit
        or roll back together.
        """
        import re

        if not client_id or not idempotency_key:
            raise ValueError("client_id and idempotency_key are required")
        if not isinstance(request_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", request_sha256):
            raise ValueError("request_sha256 must be a lowercase SHA-256 hex digest")

        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                    (client_id + ":" + idempotency_key,),
                )
                cursor.execute(
                    """
                    SELECT request_sha256, place_id
                      FROM kg_place.place_creation_idempotency
                     WHERE client_id = %s AND idempotency_key = %s
                     FOR UPDATE
                    """,
                    (client_id, idempotency_key),
                )
                existing = cursor.fetchone()
                if existing is not None:
                    if existing[0] != request_sha256:
                        raise PlacePersistenceError("IDEMPOTENCY_KEY_REUSED")
                    return existing[1]

                self._insert_place(cursor, place)
                cursor.execute(
                    """
                    INSERT INTO kg_place.place_creation_idempotency
                        (client_id, idempotency_key, request_sha256, place_id)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (client_id, idempotency_key, request_sha256, place["place_id"]),
                )
                return place["place_id"]

    def _lock_current(self, cursor, place_id, expected_version):
        cursor.execute("SELECT current_version FROM kg_place.place_records WHERE place_id = %s FOR UPDATE", (place_id,))
        row = cursor.fetchone()
        if row is None:
            raise PlacePersistenceError("PLACE_NOT_FOUND")
        if row[0] != expected_version:
            raise PlaceVersionConflict("PLACE_VERSION_CONFLICT")

    def append_place_version(self, place_id: str, version: dict) -> None:
        expected = version["expected_version"]
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                self._lock_current(cursor, place_id, expected)
                cursor.execute("""INSERT INTO kg_place.place_record_versions
                    (place_id, version, place_class, lifecycle_status, privacy_class,
                     verification_status, verification_scope, valid_from, valid_to,
                     source_refs, recorded_at, recorded_by_principal_ref)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s)""",
                    (place_id, expected + 1, version["place_class"], version["lifecycle_status"],
                     version["privacy_class"], version["verification_status"],
                     version.get("verification_scope"), version.get("valid_from"),
                     version.get("valid_to"), json.dumps(version.get("sources", [])),
                     version["recorded_at"], version["recorded_by_principal_ref"]))
                cursor.execute("""INSERT INTO kg_place.place_names
                    (place_id, place_version, name_value, language_code, name_type,
                     source_ref, valid_from, valid_to)
                    SELECT place_id, %s, name_value, language_code, name_type,
                           source_ref, valid_from, valid_to
                      FROM kg_place.place_names WHERE place_id = %s AND place_version = %s""",
                    (expected + 1, place_id, expected))
                cursor.execute("""INSERT INTO kg_place.place_events
                    (place_id, place_version, event_type, actor_principal_ref,
                     reason_code, event_metadata, occurred_at)
                    VALUES (%s,%s,'attributes_revised',%s,'attributes_revised',%s::jsonb,%s)""",
                    (place_id, expected + 1, version["recorded_by_principal_ref"],
                     json.dumps({"previous_version": expected}), version["recorded_at"]))

    def append_name(self, place_id: str, version: int, name: dict) -> None:
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                self._lock_current(cursor, place_id, version)
                cursor.execute("""INSERT INTO kg_place.place_names
                    (place_id, place_version, name_value, language_code, name_type,
                     source_ref, valid_from, valid_to)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (place_id, version, name["value"], name["language"], name["name_type"],
                     name.get("source_ref"), name.get("valid_from"), name.get("valid_to")))
                cursor.execute("""INSERT INTO kg_place.place_events
                    (place_id, place_version, event_type, actor_principal_ref,
                     reason_code, event_metadata, occurred_at)
                    VALUES (%s,%s,'name_added',%s,'name_added',%s::jsonb,%s)""",
                    (place_id, version, name["recorded_by_principal_ref"],
                     json.dumps({"name_type": name["name_type"]}), name["recorded_at"]))

    def append_relationship(self, place_id: str, version: int, relationship: dict) -> None:
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                self._lock_current(cursor, place_id, version)
                cursor.execute("""INSERT INTO kg_place.place_relationships
                    (source_place_id, source_version, relationship_type, target_place_id,
                     relationship_status, valid_from, valid_to, source_refs, recorded_by_principal_ref)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)""",
                    (place_id, version, relationship["relationship_type"],
                     relationship["target_place_id"], relationship["relationship_status"],
                     relationship.get("valid_from"), relationship.get("valid_to"),
                     json.dumps(relationship.get("sources", [])),
                     relationship["recorded_by_principal_ref"]))
                cursor.execute("""INSERT INTO kg_place.place_events
                    (place_id, place_version, event_type, actor_principal_ref,
                     reason_code, event_metadata)
                    VALUES (%s,%s,'relationship_asserted',%s,'relationship_asserted',%s::jsonb)""",
                    (place_id, version, relationship["recorded_by_principal_ref"],
                     json.dumps({"relationship_type": relationship["relationship_type"],
                                 "target_place_id": relationship["target_place_id"],
                                 "relationship_status": relationship["relationship_status"]})))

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
