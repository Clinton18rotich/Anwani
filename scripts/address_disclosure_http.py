"""Framework-neutral authenticated handlers for private address disclosure.

These handlers are not mounted by the public WSGI API. Production wiring must
supply independent client and end-user authentication adapters.
"""
from __future__ import annotations

import threading
import time

from scripts.address_disclosure_service import DisclosureError


class AddressDisclosureHttpHandlers:
    def __init__(self, *, service, client_authenticator, actor_authenticator,
                 requests_per_minute=30, clock=time.monotonic):
        if not callable(client_authenticator) or not callable(actor_authenticator):
            raise TypeError("trusted client and actor authenticators are required")
        for method in ("issue", "read", "revoke"):
            if not callable(getattr(service, method, None)):
                raise TypeError(f"service.{method} is required")
        if not isinstance(requests_per_minute, int) or isinstance(requests_per_minute, bool) or requests_per_minute < 1:
            raise ValueError("requests_per_minute must be a positive integer")
        if not callable(clock):
            raise ValueError("clock must be callable")
        self.service = service
        self.authenticate_client = client_authenticator
        self.authenticate_actor = actor_authenticator
        self.requests_per_minute = requests_per_minute
        self.clock = clock
        self._windows = {}
        self._lock = threading.Lock()

    @staticmethod
    def _response(status, body):
        return {
            "status": status,
            "headers": {"Cache-Control": "no-store", "Content-Type": "application/json"},
            "body": body,
        }

    @staticmethod
    def _object(body, allowed):
        if not isinstance(body, dict) or set(body) != set(allowed):
            raise DisclosureError("INVALID_REQUEST", 400)
        return body

    def _identity(self, headers, action):
        try:
            client_id = self.authenticate_client(headers)
            actor_ref = self.authenticate_actor(headers, client_id, action)
        except Exception:
            raise DisclosureError("ACCESS_DENIED", 401) from None
        if not isinstance(client_id, str) or not client_id or not isinstance(actor_ref, str) or not actor_ref:
            raise DisclosureError("ACCESS_DENIED", 401)
        now = self.clock()
        with self._lock:
            window = self._windows.get(client_id)
            if window is None or now - window[0] >= 60:
                window = [now, 0]
                self._windows[client_id] = window
            if window[1] >= self.requests_per_minute:
                raise DisclosureError("RATE_LIMITED", 429)
            window[1] += 1
            if len(self._windows) > 4096:
                self._windows = {
                    key: value for key, value in self._windows.items()
                    if now - value[0] < 60
                }
        return client_id, actor_ref

    def create_grant(self, *, headers, body):
        try:
            client_id, actor_ref = self._identity(headers, "address_disclosure:issue")
            values = self._object(body, {
                "address_id", "address_version", "shipment_reference",
                "participant_ref", "participant_role", "purpose", "fields",
                "consent_assertion", "expires_at",
            })
            key = headers.get("Idempotency-Key") if isinstance(headers, dict) else None
            if not isinstance(key, str) or not key:
                raise DisclosureError("IDEMPOTENCY_KEY_REQUIRED", 400)
            from datetime import datetime
            expiry = values["expires_at"]
            if isinstance(expiry, str):
                try:
                    expiry = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                except ValueError:
                    raise DisclosureError("INVALID_REQUEST", 400) from None
            result = self.service.issue(
                client_id=client_id, **{k: v for k, v in values.items() if k != "expires_at"},
                granted_by_principal_ref=actor_ref, expires_at=expiry,
                idempotency_key=key,
            )
            return self._response(201, {"data": result})
        except DisclosureError as error:
            return self._response(error.status, {"error": {"code": error.code}})
        except Exception:
            return self._response(503, {"error": {"code": "DISCLOSURE_UNAVAILABLE"}})

    def read_location(self, *, headers, body):
        try:
            client_id, actor_ref = self._identity(headers, "address_disclosure:read")
            values = self._object(body, {
                "grant_id", "shipment_reference", "participant_ref",
                "participant_role", "purpose", "fields",
            })
            result = self.service.read(
                client_id=client_id, actor_principal_ref=actor_ref, **values,
            )
            return self._response(200, {"data": result})
        except DisclosureError as error:
            return self._response(error.status, {"error": {"code": error.code}})
        except Exception:
            return self._response(503, {"error": {"code": "DISCLOSURE_UNAVAILABLE"}})

    def revoke_grant(self, *, headers, body):
        try:
            _, actor_ref = self._identity(headers, "address_disclosure:revoke")
            values = self._object(body, {"grant_id", "reason_code"})
            result = self.service.revoke(
                grant_id=values["grant_id"], actor_principal_ref=actor_ref,
                reason_code=values["reason_code"],
            )
            return self._response(200, {"data": result})
        except DisclosureError as error:
            return self._response(error.status, {"error": {"code": error.code}})
        except Exception:
            return self._response(503, {"error": {"code": "DISCLOSURE_UNAVAILABLE"}})
