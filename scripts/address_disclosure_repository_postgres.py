"""PostgreSQL persistence for purpose-bound address disclosure grants.

Uses migration 004, which remains a DRAFT until separately approved. The
repository stores references and audit metadata only, never decrypted location
fields or consent tokens.
"""
from __future__ import annotations

import json
from uuid import UUID


class DisclosureIdempotencyConflict(Exception):
    code = "IDEMPOTENCY_CONFLICT"


class PostgresAddressDisclosureRepository:
    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        self.connection_factory = connection_factory

    def create_grant(self, grant):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                    (grant["client_id"] + ":" + grant["idempotency_key"],),
                )
                cursor.execute(
                    """SELECT grant_id, request_sha256
                         FROM kg_place.address_disclosure_grants
                        WHERE requesting_client_id = %s AND idempotency_key = %s
                        FOR UPDATE""",
                    (grant["client_id"], grant["idempotency_key"]),
                )
                existing = cursor.fetchone()
                if existing:
                    existing_id, existing_digest = existing
                    if str(existing_digest).strip() != grant["request_sha256"]:
                        raise DisclosureIdempotencyConflict()
                    return str(existing_id)
                cursor.execute(
                    """INSERT INTO kg_place.address_disclosure_grants (
                        grant_id, place_id, place_version, requesting_client_id,
                        idempotency_key, request_sha256, shipment_reference,
                        participant_ref, participant_role, purpose, permitted_fields,
                        consent_evidence_ref, granted_by_principal_ref, granted_at, expires_at
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s)""",
                    (
                        grant["grant_id"], grant["address_id"], grant["address_version"],
                        grant["client_id"], grant["idempotency_key"], grant["request_sha256"],
                        grant["shipment_reference"], grant["participant_ref"],
                        grant["participant_role"], grant["purpose"],
                        json.dumps(grant["fields"]), grant["consent_evidence_ref"],
                        grant["granted_by_principal_ref"], grant["granted_at"],
                        grant["expires_at"],
                    ),
                )
                cursor.execute(
                    """INSERT INTO kg_place.address_disclosure_events (
                        event_id, grant_id, event_type, actor_principal_ref,
                        occurred_at, request_reference
                    ) VALUES (%s,%s,'issued',%s,%s,%s)""",
                    (
                        __import__("uuid").uuid4(), grant["grant_id"],
                        grant["granted_by_principal_ref"], grant["granted_at"],
                        grant["idempotency_key"],
                    ),
                )
                return grant["grant_id"]

    def get_grant(self, grant_id):
        try:
            UUID(str(grant_id))
        except (ValueError, TypeError, AttributeError):
            return None
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT g.grant_id, g.place_id, g.place_version,
                              g.requesting_client_id, g.shipment_reference,
                              g.participant_ref, g.participant_role, g.purpose,
                              g.permitted_fields, g.granted_by_principal_ref,
                              g.granted_at, g.expires_at,
                              EXISTS (
                                  SELECT 1 FROM kg_place.address_disclosure_events e
                                   WHERE e.grant_id = g.grant_id AND e.event_type = 'revoked'
                              )
                         FROM kg_place.address_disclosure_grants g
                        WHERE g.grant_id = %s""",
                    (str(grant_id),),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                fields = row[8] if isinstance(row[8], list) else json.loads(row[8])
                return {
                    "grant_id": str(row[0]), "address_id": row[1],
                    "address_version": row[2], "client_id": row[3],
                    "shipment_reference": row[4], "participant_ref": row[5],
                    "participant_role": row[6], "purpose": row[7],
                    "fields": fields, "granted_by_principal_ref": row[9],
                    "granted_at": row[10], "expires_at": row[11],
                    "revoked_at": True if row[12] else None,
                }

    def authorize_access(self, *, grant_id, client_id, shipment_reference,
                         participant_ref, participant_role, purpose, fields,
                         actor_principal_ref, now):
        """Lock the grant, revalidate its full binding and append access audit atomically."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT g.place_id, g.place_version, g.requesting_client_id,
                              g.shipment_reference, g.participant_ref, g.participant_role,
                              g.purpose, g.permitted_fields, g.granted_by_principal_ref,
                              g.granted_at, g.expires_at,
                              EXISTS (SELECT 1 FROM kg_place.address_disclosure_events e
                                       WHERE e.grant_id = g.grant_id AND e.event_type = 'revoked')
                         FROM kg_place.address_disclosure_grants g
                        WHERE g.grant_id = %s
                        FOR UPDATE""",
                    (grant_id,),
                )
                row = cursor.fetchone()
                if row is None:
                    raise ValueError("DISCLOSURE_NOT_FOUND")
                allowed_fields = row[7] if isinstance(row[7], list) else json.loads(row[7])
                if (row[2] != client_id or row[3] != shipment_reference
                        or row[4] != participant_ref or row[5] != participant_role
                        or row[6] != purpose):
                    raise ValueError("DISCLOSURE_SCOPE_MISMATCH")
                if row[11]:
                    raise ValueError("DISCLOSURE_REVOKED")
                if row[10] <= now:
                    raise ValueError("DISCLOSURE_EXPIRED")
                if not fields or any(field not in allowed_fields for field in fields):
                    raise ValueError("FIELD_NOT_PERMITTED")
                cursor.execute(
                    """INSERT INTO kg_place.address_disclosure_events (
                        event_id, grant_id, event_type, actor_principal_ref,
                        occurred_at
                    ) VALUES (%s,%s,'accessed',%s,%s)""",
                    (__import__("uuid").uuid4(), grant_id, actor_principal_ref, now),
                )
                return {
                    "address_id": row[0], "address_version": row[1],
                    "client_id": row[2], "shipment_reference": row[3],
                    "participant_ref": row[4], "participant_role": row[5],
                    "purpose": row[6], "fields": allowed_fields,
                    "granted_by_principal_ref": row[8],
                    "granted_at": row[9], "expires_at": row[10],
                }

    def get_private_payload(self, *, address_id, address_version, payload_kind):
        """Fetch one encrypted private feature envelope; never returns plaintext."""
        if (not isinstance(address_id, str) or not address_id or len(address_id) > 80
                or not isinstance(address_version, int) or isinstance(address_version, bool)
                or address_version < 1
                or payload_kind not in {
                    "precise_point", "entrance_geometry", "access_path", "access_instructions"
                }):
            raise ValueError("invalid private payload reference")
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT payload_id, feature_id, feature_version, payload_kind,
                              ciphertext, nonce, authentication_tag, algorithm,
                              key_reference, key_version, associated_data_version
                         FROM kg_place.private_spatial_payloads
                        WHERE place_id = %s AND place_version = %s AND payload_kind = %s
                        ORDER BY recorded_at DESC
                        LIMIT 2""",
                    (address_id, address_version, payload_kind),
                )
                rows = cursor.fetchall()
                if len(rows) != 1:
                    if len(rows) > 1:
                        raise RuntimeError("ambiguous private payload versions")
                    return None
                row = rows[0]
                return {
                    "payload_id": str(row[0]), "address_id": address_id,
                    "address_version": address_version, "feature_id": row[1],
                    "feature_version": row[2], "payload_kind": row[3],
                    "ciphertext": bytes(row[4]), "nonce": bytes(row[5]),
                    "authentication_tag": bytes(row[6]), "algorithm": row[7],
                    "key_reference": row[8], "key_version": row[9],
                    "associated_data_version": row[10],
                }

    def revoke_grant(self, *, grant_id, actor_principal_ref, reason_code, now):
        """Serialize revocation with access authorization on the grant row."""
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT g.granted_by_principal_ref, g.participant_ref,
                              EXISTS (SELECT 1 FROM kg_place.address_disclosure_events e
                                       WHERE e.grant_id = g.grant_id AND e.event_type = 'revoked')
                         FROM kg_place.address_disclosure_grants g
                        WHERE g.grant_id = %s
                        FOR UPDATE""",
                    (grant_id,),
                )
                row = cursor.fetchone()
                if row is None:
                    raise ValueError("DISCLOSURE_NOT_FOUND")
                if actor_principal_ref not in {row[0], row[1]}:
                    raise ValueError("DISCLOSURE_SCOPE_MISMATCH")
                if row[2]:
                    return False
                cursor.execute(
                    """INSERT INTO kg_place.address_disclosure_events (
                        event_id, grant_id, event_type, actor_principal_ref,
                        reason_code, occurred_at
                    ) VALUES (%s,%s,'revoked',%s,%s,%s)""",
                    (__import__("uuid").uuid4(), grant_id, actor_principal_ref, reason_code, now),
                )
                return True

    def append_event(self, event):
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO kg_place.address_disclosure_events (
                        event_id, grant_id, event_type, actor_principal_ref,
                        reason_code, occurred_at, request_reference
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        event["event_id"], event["grant_id"], event["event_type"],
                        event["actor_principal_ref"], event.get("reason_code"),
                        event["occurred_at"], event.get("request_reference"),
                    ),
                )
