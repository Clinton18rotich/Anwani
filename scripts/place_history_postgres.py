"""Bitemporal read queries for Anwani place identity history.

This repository returns only registry attributes, names, relationships and audit
events. It does not return geometry or private access instructions. Callers must
apply place privacy and principal-scope checks before exposing any result.
"""
from __future__ import annotations

import json
from typing import Callable


class PlaceHistoryRepository:
    def __init__(self, connection_factory: Callable):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    @staticmethod
    def _json(value):
        return json.loads(value) if isinstance(value, str) else value

    @staticmethod
    def _date(value):
        return value.isoformat() if value else None

    def get_as_of(self, place_id: str, as_of_date, known_as_of=None):
        """Return the version valid on as_of_date and recorded by known_as_of."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT place_id, version, place_class, lifecycle_status,
                              privacy_class, verification_status, verification_scope,
                              valid_from, valid_to, source_refs, recorded_at
                         FROM kg_place.place_record_versions
                        WHERE place_id = %s
                          AND (%s IS NULL OR recorded_at <= %s)
                          AND (valid_from IS NULL OR valid_from <= %s)
                          AND (valid_to IS NULL OR valid_to >= %s)
                        ORDER BY recorded_at DESC, version DESC
                        LIMIT 1""",
                    (place_id, known_as_of, known_as_of, as_of_date, as_of_date),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                version = row[1]
                cursor.execute(
                    """SELECT name_value, language_code, name_type, source_ref,
                              valid_from, valid_to, recorded_at
                         FROM kg_place.place_names
                        WHERE place_id = %s AND place_version = %s
                          AND (%s IS NULL OR recorded_at <= %s)
                          AND (valid_from IS NULL OR valid_from <= %s)
                          AND (valid_to IS NULL OR valid_to >= %s)
                        ORDER BY name_id""",
                    (place_id, version, known_as_of, known_as_of, as_of_date, as_of_date),
                )
                names = [
                    {"value": item[0], "language": item[1], "name_type": item[2],
                     "source_ref": item[3], "valid_from": self._date(item[4]),
                     "valid_to": self._date(item[5]), "recorded_at": item[6].isoformat()}
                    for item in cursor.fetchall()
                ]
                cursor.execute(
                    """SELECT relationship_type, target_place_id, relationship_status,
                              valid_from, valid_to, source_refs, recorded_at
                         FROM kg_place.place_relationships
                        WHERE source_place_id = %s AND source_version = %s
                          AND (%s IS NULL OR recorded_at <= %s)
                          AND (valid_from IS NULL OR valid_from <= %s)
                          AND (valid_to IS NULL OR valid_to >= %s)
                        ORDER BY relationship_id""",
                    (place_id, version, known_as_of, known_as_of, as_of_date, as_of_date),
                )
                relationships = [
                    {"relationship_type": item[0], "target_place_id": item[1],
                     "status": item[2], "valid_from": self._date(item[3]),
                     "valid_to": self._date(item[4]), "source_refs": self._json(item[5]),
                     "recorded_at": item[6].isoformat()}
                    for item in cursor.fetchall()
                ]
                return {
                    "place_id": row[0], "record_version": version,
                    "place_class": row[2], "lifecycle_status": row[3],
                    "privacy_class": row[4], "verification_status": row[5],
                    "verification_scope": row[6], "valid_from": self._date(row[7]),
                    "valid_to": self._date(row[8]), "sources": self._json(row[9]),
                    "recorded_at": row[10].isoformat(), "names": names,
                    "relationships": relationships, "as_of_date": str(as_of_date),
                    "known_as_of": known_as_of.isoformat() if known_as_of else None,
                }

    def timeline(self, place_id: str, known_as_of=None):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT event_id, place_version, event_type, actor_principal_ref,
                              reason_code, event_metadata, occurred_at
                         FROM kg_place.place_events
                        WHERE place_id = %s
                          AND (%s IS NULL OR occurred_at <= %s)
                        ORDER BY occurred_at, event_id""",
                    (place_id, known_as_of, known_as_of),
                )
                return [
                    {"event_id": row[0], "record_version": row[1],
                     "event_type": row[2], "actor_principal_ref": row[3],
                     "reason_code": row[4], "metadata": self._json(row[5]),
                     "occurred_at": row[6].isoformat()}
                    for row in cursor.fetchall()
                ]

    def search_name(self, name: str, as_of_date, known_as_of=None, limit=20):
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT n.place_id, n.place_version, n.name_value,
                              n.language_code, n.name_type, n.source_ref,
                              n.valid_from, n.valid_to, n.recorded_at,
                              v.place_class, v.lifecycle_status, v.privacy_class,
                              v.verification_status
                         FROM kg_place.place_names n
                         JOIN kg_place.place_record_versions v
                           ON v.place_id = n.place_id AND v.version = n.place_version
                        WHERE lower(n.name_value) = lower(%s)
                          AND (%s IS NULL OR n.recorded_at <= %s)
                          AND (n.valid_from IS NULL OR n.valid_from <= %s)
                          AND (n.valid_to IS NULL OR n.valid_to >= %s)
                          AND (%s IS NULL OR v.recorded_at <= %s)
                          AND (v.valid_from IS NULL OR v.valid_from <= %s)
                          AND (v.valid_to IS NULL OR v.valid_to >= %s)
                        ORDER BY n.place_id, n.recorded_at DESC
                        LIMIT %s""",
                    (name, known_as_of, known_as_of, as_of_date, as_of_date,
                     known_as_of, known_as_of, as_of_date, as_of_date, limit),
                )
                return [
                    {"place_id": row[0], "record_version": row[1], "matched_name": row[2],
                     "language": row[3], "name_type": row[4], "source_ref": row[5],
                     "valid_from": self._date(row[6]), "valid_to": self._date(row[7]),
                     "recorded_at": row[8].isoformat(), "place_class": row[9],
                     "lifecycle_status": row[10], "privacy_class": row[11],
                     "verification_status": row[12]}
                    for row in cursor.fetchall()
                ]
