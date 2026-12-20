"""Read-only, provenance-aware Anwani county reference API (WSGI, stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
import uuid
import threading
from pathlib import Path
from urllib.parse import parse_qs

try:
    from scripts.validate_county_data import (
        ROOT,
        load_json,
        validate_county_register,
    )
except ModuleNotFoundError:
    from validate_county_data import (
        ROOT,
        load_json,
        validate_county_register,
    )


SUPPORTED_SCOPES = frozenset({
    "geography:counties:read",
    "geography:admin-units:read",
    "geography:places:read",
    "places:create",
    "geography:geocode:read",
    "places:private:read",
    "geography:addresses:read",
    "geography:spatial:read",
    "geography:sources:read",
})


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    padded = value + ("=" * (-len(value) % 4))
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _cursor_encode(offset: int, release: str, secret: bytes) -> str:
    raw = _json_bytes({"offset": offset, "release": release})
    signature = hmac.new(secret, raw, hashlib.sha256).digest()
    return _b64url_encode(raw) + "." + _b64url_encode(signature)


def _cursor_decode(value: str, release: str, secret: bytes) -> int:
    if not value or len(value) > 384 or value.count(".") != 1:
        raise ValueError("Invalid continuation cursor")
    payload_part, signature_part = value.split(".", 1)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", payload_part) or not re.fullmatch(r"[A-Za-z0-9_-]+", signature_part):
        raise ValueError("Invalid continuation cursor")
    raw = _b64url_decode(payload_part)
    supplied_signature = _b64url_decode(signature_part)
    expected_signature = hmac.new(secret, raw, hashlib.sha256).digest()
    if not hmac.compare_digest(supplied_signature, expected_signature):
        raise ValueError("Invalid continuation cursor signature")
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict) or set(payload) != {"offset", "release"}:
        raise ValueError("Invalid continuation cursor")
    if payload.get("release") != release:
        raise ValueError("Cursor belongs to a different dataset release")
    offset = payload.get("offset")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("Invalid continuation cursor")
    return offset


def create_app(
    *,
    counties_path: Path | str | None = None,
    sources_path: Path | str | None = None,
    token_hash: str | None = None,
    client_credentials: list[dict] | None = None,
    requests_per_minute: int = 120,
    rate_window_seconds: int = 60,
    clock=time.monotonic,
    address_repository=None,
    address_dataset_release: str | None = None,
    disclosure_handlers=None,
    place_registry=None,
    forward_geocoding_service=None,
    reverse_geocoding_service=None,
):
    counties_path = Path(counties_path or ROOT / "data/master/counties.json")
    sources_path = Path(sources_path or ROOT / "data/metadata/sources.json")
    legacy_token_hash = token_hash if token_hash is not None else os.environ.get("ANWANI_API_TOKEN_SHA256", "")
    if client_credentials is None:
        configured_clients = os.environ.get("ANWANI_API_CLIENTS_JSON", "")
        if configured_clients:
            try:
                client_credentials = json.loads(configured_clients)
            except json.JSONDecodeError as error:
                raise ValueError("ANWANI_API_CLIENTS_JSON must contain valid JSON") from error
        elif legacy_token_hash:
            client_credentials = [{
                "client_id": "development-client",
                "token_sha256": legacy_token_hash,
                "scopes": ["geography:counties:read"],
                "active": True,
            }]
        else:
            client_credentials = []
    if disclosure_handlers is not None and any(
        not callable(getattr(disclosure_handlers, name, None))
        for name in ("create_grant", "read_location", "revoke_grant")
    ):
        raise ValueError("disclosure_handlers must provide create_grant, read_location and revoke_grant")
    if place_registry is not None and not any(callable(getattr(place_registry, name, None)) for name in ("get_place", "create_candidate_idempotent")):
        raise ValueError("place_registry must provide canonical place read or durable idempotent creation")
    if forward_geocoding_service is not None and not callable(getattr(forward_geocoding_service, "search", None)):
        raise ValueError("forward_geocoding_service must provide search")
    if reverse_geocoding_service is not None and not callable(reverse_geocoding_service):
        raise ValueError("reverse_geocoding_service must be callable")
    if not isinstance(client_credentials, list):
        raise ValueError("client_credentials must be a list")
    credentials = []
    seen_clients = set()
    seen_hashes = set()
    for item in client_credentials:
        if not isinstance(item, dict):
            raise ValueError("Each API client credential must be an object")
        client_id = item.get("client_id")
        token_digest = item.get("token_sha256")
        scopes = item.get("scopes")
        active = item.get("active", True)
        if not isinstance(client_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", client_id):
            raise ValueError("API client ID is invalid")
        if not isinstance(token_digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", token_digest):
            raise ValueError("API client token_sha256 must be a SHA-256 digest")
        if not isinstance(scopes, list) or not scopes or any(not isinstance(scope, str) or scope not in SUPPORTED_SCOPES for scope in scopes):
            raise ValueError("API client scopes contain an unsupported permission")
        if len(set(scopes)) != len(scopes) or not isinstance(active, bool):
            raise ValueError("API client scopes or active flag are invalid")
        normalized_digest = token_digest.lower()
        if client_id in seen_clients or normalized_digest in seen_hashes:
            raise ValueError("API client IDs and token digests must be unique")
        seen_clients.add(client_id)
        seen_hashes.add(normalized_digest)
        credentials.append({
            "client_id": client_id,
            "token_sha256": normalized_digest,
            "scopes": tuple(scopes),
            "active": active,
        })
    if not isinstance(requests_per_minute, int) or isinstance(requests_per_minute, bool) or requests_per_minute < 1:
        raise ValueError("requests_per_minute must be a positive integer")
    if not isinstance(rate_window_seconds, int) or isinstance(rate_window_seconds, bool) or rate_window_seconds < 1:
        raise ValueError("rate_window_seconds must be a positive integer")
    if not callable(clock):
        raise ValueError("clock must be callable")

    counties_doc = load_json(counties_path)
    sources_doc = load_json(sources_path)
    counties = validate_county_register(counties_doc, sources_doc)
    sources = {
        source["source_id"]: source
        for source in sources_doc.get("sources", [])
        if isinstance(source, dict) and isinstance(source.get("source_id"), str)
    }
    release = str(counties_doc.get("version", "unversioned"))
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", release):
        raise ValueError("County dataset version is invalid")

    usage = {}
    usage_lock = threading.Lock()

    def response(start_response, status, payload, headers=None):
        body = _json_bytes(payload)
        base_headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "private, max-age=300, stale-while-revalidate=3600"),
            ("Vary", "Authorization"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Request-ID", payload.get("meta", {}).get("request_id") or payload.get("error", {}).get("request_id", "")),
        ]
        if headers:
            base_headers.extend(headers)
        start_response(status, base_headers)
        return [body]

    def app(environ, start_response):
        request_id = str(uuid.uuid4())
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "")
        if method == "GET" and path == "/healthz":
            return response(start_response, "200 OK", {
                "data": {"status": "ok"},
                "meta": {"request_id": request_id},
            }, [("Cache-Control", "no-store")])

        if method == "GET" and path == "/v1/capabilities":
            return response(start_response, "200 OK", {
                "data": {
                    "service_status": "development_only",
                    "api_version": "v1",
                    "dataset_release": release,
                    "authentication": {
                        "scheme": "Bearer",
                        "required_for_data_endpoints": True,
                    },
                    "available_resources": [
                        *([{
                            "id": "private_address_disclosure",
                            "verification": "authenticated-client-and-actor-consent-bound-grants",
                            "endpoints": [
                                "POST /v1/address-disclosures",
                                "POST /v1/address-disclosures/read",
                                "POST /v1/address-disclosures/revoke",
                            ],
                            "private_fields": True,
                            "shipment_bound": True,
                        }] if disclosure_handlers is not None else []),
                        *([{
                            "id": "address_resolution",
                            "verification": "address-profile-and-place-version",
                            "endpoints": ["GET /v1/addresses/{addressId}?version={addressVersion}"],
                            "historical_versions": True,
                            "private_fields_included": False,
                        }] if address_repository is not None and address_dataset_release else []),
                        *([{"id": "place_identity", "verification": "versioned-canonical-record",
                            "endpoints": ["GET /v1/places/{placeId}"],
                            "private_records_require_explicit_scope": True}] if place_registry is not None and callable(getattr(place_registry, "get_place", None)) else []),
                        {
                            "id": "county_reference",
                            "verification": "record-level",
                            "endpoints": ["GET /v1/counties", "GET /v1/counties/{countyId}"],
                            "pagination": {"supported": True, "maximum_page_size": 100},
                        },
                        {
                            "id": "public_source_metadata",
                            "verification": "source-record-level",
                            "endpoints": ["GET /v1/sources", "GET /v1/sources/{sourceId}"],
                            "pagination": {"supported": True, "maximum_page_size": 100},
                        },
                    ],
                    "not_yet_available": [
                        "administrative_unit_lookup",
                        "geocoding",
                        "reverse_geocoding",
                        "place_search",
                        "verified_boundaries",
                        "point_in_area",
                        "proximity_search",
                        "routing",
                        "travel_time_estimates",
                    ],
                },
                "meta": {"api_version": "v1", "dataset_release": release, "request_id": request_id},
            }, [("Cache-Control", "no-store")])

        disclosure_routes = {
            "/v1/address-disclosures": "create_grant",
            "/v1/address-disclosures/read": "read_location",
            "/v1/address-disclosures/revoke": "revoke_grant",
        }
        if method == "POST" and path in disclosure_routes and disclosure_handlers is not None:
            if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                return response(start_response, "415 Unsupported Media Type", {
                    "error": {"code": "UNSUPPORTED_MEDIA_TYPE", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                raw_length = environ.get("CONTENT_LENGTH", "")
                if not raw_length or not re.fullmatch(r"[0-9]{1,5}", raw_length):
                    raise ValueError
                body_length = int(raw_length)
                if body_length < 2 or body_length > 16384:
                    raise OverflowError
                raw_body = environ["wsgi.input"].read(body_length)
                if len(raw_body) != body_length:
                    raise ValueError
                request_body = json.loads(raw_body.decode("utf-8"))
                if not isinstance(request_body, dict):
                    raise ValueError
            except OverflowError:
                return response(start_response, "413 Content Too Large", {
                    "error": {"code": "REQUEST_TOO_LARGE", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except Exception:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            request_headers = {}
            for key, value in environ.items():
                if key.startswith("HTTP_"):
                    request_headers[key[5:].replace("_", "-").title()] = value
            if environ.get("CONTENT_TYPE"):
                request_headers["Content-Type"] = environ["CONTENT_TYPE"]
            result = getattr(disclosure_handlers, disclosure_routes[path])(
                headers=request_headers, body=request_body,
            )
            status_code = result.get("status", 503)
            phrases = {
                200: "OK", 201: "Created", 400: "Bad Request", 401: "Unauthorized",
                403: "Forbidden", 404: "Not Found", 409: "Conflict", 413: "Content Too Large",
                415: "Unsupported Media Type", 429: "Too Many Requests", 503: "Service Unavailable",
            }
            if status_code not in phrases:
                status_code = 503
                result = {"body": {"error": {"code": "DISCLOSURE_UNAVAILABLE"}}}
            return response(
                start_response, f"{status_code} {phrases[status_code]}",
                result.get("body", {"error": {"code": "DISCLOSURE_UNAVAILABLE"}}),
                [("Cache-Control", "private, no-store")],
            )

        place_create_path = path == "/v1/places" and place_registry is not None and callable(getattr(place_registry, "create_candidate_idempotent", None))
        place_read_match = re.fullmatch(r"/v1/places/([^/]+)", path)
        place_read_path = bool(place_read_match and place_registry is not None and callable(getattr(place_registry, "get_place", None)))
        forward_geocode_path = path == "/v1/geocode/forward"
        reverse_geocode_path = path == "/v1/geocode/reverse"
        post_enabled = (
            (place_create_path and place_registry is not None)
            or (forward_geocode_path and forward_geocoding_service is not None)
            or (reverse_geocode_path and reverse_geocoding_service is not None)
        )
        if method != "GET" and not (method == "POST" and post_enabled):
            allow = "GET, POST" if post_enabled else "GET"
            return response(start_response, "405 Method Not Allowed", {
                "error": {"code": "METHOD_NOT_ALLOWED", "message": "Method is not supported for this resource.", "request_id": request_id}
            }, [("Allow", allow), ("Cache-Control", "no-store")])

        if not credentials:
            return response(start_response, "503 Service Unavailable", {
                "error": {"code": "SERVICE_NOT_CONFIGURED", "message": "API client authentication is not configured.", "request_id": request_id}
            }, [("Cache-Control", "no-store")])

        authorization = environ.get("HTTP_AUTHORIZATION", "")
        scheme, _, supplied = authorization.partition(" ")
        if scheme.lower() != "bearer" or not supplied or len(supplied) > 4096:
            supplied = ""
        supplied_hash = hashlib.sha256(supplied.encode("utf-8")).hexdigest()
        matched_client = None
        for credential in credentials:
            if hmac.compare_digest(supplied_hash, credential["token_sha256"]):
                matched_client = credential
        if matched_client is None:
            return response(start_response, "401 Unauthorized", {
                "error": {"code": "ACCESS_DENIED", "message": "Valid client authentication is required.", "request_id": request_id}
            }, [("WWW-Authenticate", "Bearer"), ("Cache-Control", "no-store")])
        if not matched_client["active"]:
            return response(start_response, "403 Forbidden", {
                "error": {"code": "CLIENT_NOT_ACTIVE", "message": "This client account is paused. Contact Anwani support.", "request_id": request_id}
            }, [("Cache-Control", "no-store")])
        county_path = path == "/v1/counties" or re.fullmatch(r"/v1/counties/[^/]+", path)
        source_path = path == "/v1/sources" or re.fullmatch(r"/v1/sources/[^/]+", path)
        address_path = re.fullmatch(r"/v1/addresses/[^/]+", path)
        required_scope = (
            "geography:counties:read" if county_path
            else "geography:sources:read" if source_path
            else "geography:addresses:read" if address_path and address_repository is not None and address_dataset_release
            else "geography:places:read" if place_read_path
            else "places:create" if place_create_path and place_registry is not None
            else "geography:geocode:read" if (forward_geocode_path and forward_geocoding_service is not None) or (reverse_geocode_path and reverse_geocoding_service is not None)
            else None
        )
        if required_scope and required_scope not in matched_client["scopes"]:
            resource = (
                "county reference data" if required_scope == "geography:counties:read"
                else "public source metadata" if required_scope == "geography:sources:read"
                else "versioned address references" if required_scope == "geography:addresses:read"
                else "canonical place records" if required_scope == "geography:places:read"
                else "place identity creation" if required_scope == "places:create"
                else "geocoding services"
            )
            return response(start_response, "403 Forbidden", {
                "error": {
                    "code": "PERMISSION_DENIED",
                    "message": "This client is not allowed to read " + resource + ".",
                    "request_id": request_id,
                }
            }, [("Cache-Control", "no-store")])
        cursor_secret = bytes.fromhex(matched_client["token_sha256"])

        now = clock()
        retry_after = None
        with usage_lock:
            if len(usage) > 4096:
                expired = [key for key, value in usage.items() if now - value[0] >= rate_window_seconds]
                for key in expired:
                    usage.pop(key, None)
            window = usage.get(matched_client['client_id'])
            if window is None or now - window[0] >= rate_window_seconds:
                window = [now, 0]
                usage[matched_client['client_id']] = window
            if window[1] >= requests_per_minute:
                retry_after = max(1, int(window[0] + rate_window_seconds - now + 0.999))
            else:
                window[1] += 1
        if retry_after is not None:
            return response(start_response, "429 Too Many Requests", {
                "error": {"code": "RATE_LIMITED", "message": "Too many requests. Wait before trying again.", "request_id": request_id}
            }, [("Retry-After", str(retry_after)), ("Cache-Control", "no-store")])

        meta = {
            "api_version": "v1",
            "dataset_release": release,
            "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "request_id": request_id,
        }

        if place_read_path and method == "GET":
            try:
                try:
                    from scripts.place_registry import Principal
                except ModuleNotFoundError:
                    from place_registry import Principal
                principal = Principal(matched_client["client_id"], frozenset(matched_client["scopes"]))
                place_id = place_read_match.group(1)
                result = place_registry.get_place(principal, place_id)
                return response(start_response, "200 OK", {"data": result, "meta": meta},
                                [("Cache-Control", "private, no-store")])
            except Exception as error:
                code = getattr(error, "code", "PLACE_LOOKUP_UNAVAILABLE")
                status = "403 Forbidden" if code in {"PERMISSION_DENIED", "PRIVATE_PLACE_ACCESS_DENIED"} else \
                    "404 Not Found" if code == "NOT_FOUND" else \
                    "400 Bad Request" if code == "INVALID_PLACE_ID" else "503 Service Unavailable"
                return response(start_response, status, {
                    "error": {"code": code, "message": "Place lookup could not be completed.", "request_id": request_id}
                }, [("Cache-Control", "private, no-store")])

        if place_create_path and method == "POST":
            try:
                raw_length = environ.get("CONTENT_LENGTH", "")
                if not raw_length or not re.fullmatch(r"[0-9]{1,6}", raw_length):
                    raise ValueError
                body_length = int(raw_length)
                if body_length < 1 or body_length > 16384:
                    return response(start_response, "413 Payload Too Large", {
                        "error": {"code": "REQUEST_TOO_LARGE", "message": "Place request exceeds the 16 KiB limit.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                    return response(start_response, "415 Unsupported Media Type", {
                        "error": {"code": "UNSUPPORTED_MEDIA_TYPE", "message": "Content-Type must be application/json.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                payload = json.loads(environ["wsgi.input"].read(body_length).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError
                idempotency_key = environ.get("HTTP_IDEMPOTENCY_KEY", "")
                if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 200:
                    return response(start_response, "400 Bad Request", {
                        "error": {"code": "IDEMPOTENCY_KEY_REQUIRED", "message": "A valid Idempotency-Key header is required.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                try:
                    from scripts.place_registry import Principal
                except ModuleNotFoundError:
                    from place_registry import Principal
                principal = Principal(matched_client["client_id"], frozenset(matched_client["scopes"]))
                result = place_registry.create_candidate_idempotent(principal, payload, idempotency_key)
                status = "200 OK" if result.get("idempotent_replay") else "201 Created"
                return response(start_response, status, {"data": result, "meta": meta},
                                [("Cache-Control", "private, no-store")])
            except json.JSONDecodeError:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_JSON", "message": "Place request must be valid JSON.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except Exception as error:
                code = getattr(error, "code", "INVALID_REQUEST" if isinstance(error, ValueError) else "PLACE_CREATION_UNAVAILABLE")
                status = "403 Forbidden" if code == "PERMISSION_DENIED" else "400 Bad Request" if code in {
                    "INVALID_PLACE", "INVALID_PLACE_CLASS", "INVALID_LIFECYCLE_STATUS",
                    "INVALID_PRIVACY_CLASS", "INVALID_VERIFICATION_STATUS", "PLACE_NAME_REQUIRED",
                    "INVALID_NAME", "INVALID_NAME_LANGUAGE", "INVALID_NAME_TYPE",
                    "INVALID_SOURCE_REFS", "VERIFICATION_EVIDENCE_REQUIRED",
                    "INVALID_VALIDITY_INTERVAL", "IDEMPOTENCY_KEY_REQUIRED", "INVALID_REQUEST"
                } else "503 Service Unavailable"
                return response(start_response, status, {
                    "error": {"code": code, "message": "Place creation could not be completed.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])

        if forward_geocode_path and method == "POST":
            try:
                raw_length = environ.get("CONTENT_LENGTH", "")
                if not raw_length or not re.fullmatch(r"[0-9]{1,6}", raw_length):
                    raise ValueError("invalid content length")
                body_length = int(raw_length)
                if body_length < 1 or body_length > 16384:
                    return response(start_response, "413 Payload Too Large", {
                        "error": {"code": "REQUEST_TOO_LARGE", "message": "Geocoding request exceeds the 16 KiB limit.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                    return response(start_response, "415 Unsupported Media Type", {
                        "error": {"code": "UNSUPPORTED_MEDIA_TYPE", "message": "Content-Type must be application/json.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                payload = json.loads(environ["wsgi.input"].read(body_length).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("request body must be an object")
                try:
                    from scripts.place_registry import Principal
                except ModuleNotFoundError:
                    from place_registry import Principal
                principal = Principal(matched_client["client_id"], frozenset(matched_client["scopes"]))
                result = forward_geocoding_service.search(
                    payload.get("query"),
                    as_of_date=payload.get("as_of_date"),
                    namespaces=payload.get("namespaces"),
                    classifications=payload.get("classifications"),
                    limit=payload.get("limit", 25),
                    principal=principal,
                    include_restricted=payload.get("include_restricted", False),
                )
                return response(start_response, "200 OK", {"data": result, "meta": meta},
                                [("Cache-Control", "private, no-store")])
            except json.JSONDecodeError:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_JSON", "message": "Geocoding request must be valid JSON.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except ValueError as error:
                code = getattr(error, "code", "INVALID_GEOCODING_REQUEST")
                status = "403 Forbidden" if "restricted geocoding requires" in str(error) else "400 Bad Request"
                return response(start_response, status, {
                    "error": {"code": code, "message": "Geocoding request is invalid or not authorised.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except Exception:
                return response(start_response, "503 Service Unavailable", {
                    "error": {"code": "GEOCODING_UNAVAILABLE", "message": "Geocoding is temporarily unavailable.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])

        if reverse_geocode_path and method == "POST":
            try:
                raw_length = environ.get("CONTENT_LENGTH", "")
                if not raw_length or not re.fullmatch(r"[0-9]{1,6}", raw_length):
                    raise ValueError("invalid content length")
                body_length = int(raw_length)
                if body_length < 1 or body_length > 16384:
                    return response(start_response, "413 Payload Too Large", {
                        "error": {"code": "REQUEST_TOO_LARGE", "message": "Reverse geocoding request exceeds the 16 KiB limit.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                    return response(start_response, "415 Unsupported Media Type", {
                        "error": {"code": "UNSUPPORTED_MEDIA_TYPE", "message": "Content-Type must be application/json.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                payload = json.loads(environ["wsgi.input"].read(body_length).decode("utf-8"))
                allowed_fields = {"latitude", "longitude", "horizontal_accuracy_m", "as_of_date", "radius_m", "limit", "include_private"}
                if not isinstance(payload, dict) or set(payload) - allowed_fields:
                    raise ValueError("reverse geocoding request contains unsupported fields")
                try:
                    from scripts.place_registry import Principal
                except ModuleNotFoundError:
                    from place_registry import Principal
                principal = Principal(matched_client["client_id"], frozenset(matched_client["scopes"]))
                result = reverse_geocoding_service(
                    latitude=payload.get("latitude"),
                    longitude=payload.get("longitude"),
                    horizontal_accuracy_m=payload.get("horizontal_accuracy_m"),
                    as_of_date=payload.get("as_of_date"),
                    radius_m=payload.get("radius_m", 2000),
                    limit=payload.get("limit", 20),
                    include_private=payload.get("include_private", False),
                    principal=principal,
                )
                return response(start_response, "200 OK", {"data": result, "meta": meta},
                                [("Cache-Control", "private, no-store")])
            except json.JSONDecodeError:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_JSON", "message": "Reverse geocoding request must be valid JSON.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except ValueError as error:
                code = getattr(error, "code", "INVALID_GEOCODING_REQUEST")
                status = "403 Forbidden" if "private place results require" in str(error) else "400 Bad Request"
                return response(start_response, status, {
                    "error": {"code": code, "message": "Reverse geocoding request is invalid or not authorised.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            except Exception:
                return response(start_response, "503 Service Unavailable", {
                    "error": {"code": "REVERSE_GEOCODING_UNAVAILABLE", "message": "Reverse geocoding is temporarily unavailable.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])

        if address_path:
            if address_repository is None or not address_dataset_release:
                return response(start_response, "404 Not Found", {
                    "error": {"code": "NOT_FOUND", "message": "Address reference was not found.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                parsed = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True,
                                  strict_parsing=True, max_num_fields=2)
                if set(parsed) != {"version"} or len(parsed["version"]) != 1:
                    raise ValueError
                raw_version = parsed["version"][0]
                if not re.fullmatch(r"[1-9][0-9]{0,8}", raw_version):
                    raise ValueError
                requested_version = int(raw_version)
            except (ValueError, TypeError):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "An exact positive address version is required.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            address_id = address_path.group(0).rsplit("/", 1)[-1]
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,120}", address_id):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Address reference is invalid.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                address = address_repository.get_address_version(address_id, requested_version)
            except Exception:
                return response(start_response, "503 Service Unavailable", {
                    "error": {"code": "ADDRESS_LOOKUP_UNAVAILABLE", "message": "Address reference service is temporarily unavailable.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            if not address:
                return response(start_response, "404 Not Found", {
                    "error": {"code": "ADDRESS_VERSION_NOT_FOUND", "message": "Address reference or requested version was not found.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            provenance = address.get("provenance") if isinstance(address.get("provenance"), dict) else {}
            safe_address = {
                "address_id": address_id,
                "address_version": requested_version,
                "api_version": "v1",
                "dataset_release": address_dataset_release,
                "retrieved_at": meta["generated_at"],
                "destination_type": address["destination_type"],
                "resolution_status": address["resolution_status"],
                "description": address.get("description")[:500] if isinstance(address.get("description"), str) else None,
                "geographic_context": {
                    "county": address.get("county"),
                    "sub_county": address.get("sub_county"),
                    "locality": address.get("locality"),
                },
                "provenance": {
                    "source_record_refs": [item for item in provenance.get("source_record_refs", [])
                                           if isinstance(item, str) and 0 < len(item) <= 120][:30]
                        if isinstance(provenance.get("source_record_refs"), list) else [],
                    "verification_status": provenance.get("verification_status", "UNVERIFIED"),
                    "recorded_at": provenance.get("recorded_at"),
                },
            }
            return response(start_response, "200 OK", {
                "data": safe_address, "meta": meta,
            }, [("Cache-Control", "private, no-store")])

        if path == "/v1/counties":
            query = environ.get("QUERY_STRING", "")
            try:
                parsed = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=10)
            except ValueError:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "The query string is malformed.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            if any(len(values) != 1 for values in parsed.values()):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Duplicate query parameter.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            params = {key: values[0] for key, values in parsed.items()}
            if set(params) - {"limit", "cursor"}:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Unsupported query parameter.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                limit = int(params.get("limit", "50"))
                if not 1 <= limit <= 100:
                    raise ValueError
                offset = _cursor_decode(params["cursor"], release, cursor_secret) if "cursor" in params else 0
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Invalid limit or continuation cursor.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            ordered = sorted(counties, key=lambda item: item["constitutional_schedule_order"])
            page = ordered[offset:offset + limit]
            next_offset = offset + len(page)
            next_cursor = _cursor_encode(next_offset, release, cursor_secret) if next_offset < len(ordered) else None
            records = [_public_county(item, sources) for item in page]
            return response(start_response, "200 OK", {
                "data": {"items": records, "next_cursor": next_cursor},
                "meta": meta,
            })

        match = re.fullmatch(r"/v1/counties/([^/]+)", path)
        if match:
            county_id = match.group(1)
            county = next((item for item in counties if item["county_id"] == county_id), None)
            if county is None:
                return response(start_response, "404 Not Found", {
                    "error": {"code": "NOT_FOUND", "message": "County reference was not found.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            return response(start_response, "200 OK", {
                "data": _public_county(county, sources),
                "meta": meta,
            })

        if path == "/v1/sources":
            query = environ.get("QUERY_STRING", "")
            try:
                parsed = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=10)
            except ValueError:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "The query string is malformed.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            if any(len(values) != 1 for values in parsed.values()):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Duplicate query parameter.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            params = {key: values[0] for key, values in parsed.items()}
            if set(params) - {"limit", "cursor"}:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Unsupported query parameter.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                limit = int(params.get("limit", "50"))
                if not 1 <= limit <= 100:
                    raise ValueError
                offset = _cursor_decode(params["cursor"], release, cursor_secret) if "cursor" in params else 0
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Invalid limit or continuation cursor.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            ordered = sorted(sources.values(), key=lambda item: item["source_id"])
            page = ordered[offset:offset + limit]
            next_offset = offset + len(page)
            next_cursor = _cursor_encode(next_offset, release, cursor_secret) if next_offset < len(ordered) else None
            return response(start_response, "200 OK", {
                "data": {"items": [_public_source(item) for item in page], "next_cursor": next_cursor},
                "meta": meta,
            })

        match = re.fullmatch(r"/v1/sources/([^/]+)", path)
        if match:
            source_id = match.group(1)
            source = sources.get(source_id)
            if source is None:
                return response(start_response, "404 Not Found", {
                    "error": {"code": "NOT_FOUND", "message": "Source metadata was not found.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            return response(start_response, "200 OK", {
                "data": _public_source(source),
                "meta": meta,
            })

        return response(start_response, "404 Not Found", {
            "error": {"code": "NOT_FOUND", "message": "Endpoint was not found.", "request_id": request_id}
        }, [("Cache-Control", "no-store")])

    return app


def _public_source(source: dict) -> dict:
    """Return a safe source-register projection, never source documents or private evidence."""
    return {
        "source_id": source["source_id"],
        "authority": source.get("authority"),
        "document": source.get("document"),
        "classification": source.get("classification", []),
        "publication_date": source.get("publication_date"),
        "source_type": source.get("source_type"),
        "verification_status": source.get("verification_status"),
        "licensing": source.get("licensing"),
        "commercial_use": source.get("commercial_use"),
    }


def _public_county(county: dict, sources: dict) -> dict:
    return {
        "id": county["county_id"],
        "name": county["official_name"],
        "classification": "constitutional_county",
        "constitutional_schedule_order": county["constitutional_schedule_order"],
        "verification_status": county["verification_status"],
        "source_refs": county["source_refs"],
        "source_metadata": [
            {
                "source_id": sources[source_id]["source_id"],
                "authority": sources[source_id].get("authority"),
                "document": sources[source_id].get("document"),
                "publication_date": sources[source_id].get("publication_date"),
                "verification_status": sources[source_id].get("verification_status"),
            }
            for source_id in county["source_refs"]
            if source_id in sources
        ],
        "valid_from": county.get("valid_from"),
        "valid_to": county.get("valid_to"),
    }


def create_app_from_environment(environ=None, psycopg_module=None):
    """Build the WSGI API with optional durable place and address repositories.

    The service credential is hashed before it enters the in-memory credential
    adapter. Database credentials remain in the connection factory and are
    never included in capability responses or logs.
    """
    env = os.environ if environ is None else environ
    client_id = env.get("ANWANI_SERVICE_CLIENT_ID")
    token = env.get("ANWANI_SERVICE_API_TOKEN")
    credentials = []
    if bool(client_id) != bool(token):
        raise RuntimeError("ANWANI_SERVICE_CLIENT_ID and ANWANI_SERVICE_API_TOKEN must be configured together")
    if client_id and token:
        if len(token) < 32:
            raise RuntimeError("ANWANI_SERVICE_API_TOKEN must contain at least 32 characters")
        scopes = frozenset(
            scope.strip() for scope in env.get(
                "ANWANI_SERVICE_SCOPES",
                "geography:places:read,geography:addresses:read",
            ).split(",") if scope.strip()
        )
        credentials.append({
            "client_id": client_id,
            "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
            "scopes": scopes,
            "active": True,
        })

    place_registry = None
    address_repository = None
    database_url = env.get("ANWANI_DATABASE_URL")
    if database_url:
        if psycopg_module is None:
            try:
                import psycopg as psycopg_module
            except ImportError as error:
                raise RuntimeError("Install requirements-api.txt to enable the PostgreSQL place registry") from error
        try:
            from scripts.place_registry import PlaceRegistry
            from scripts.place_repository_postgres import PostgresPlaceRepository
        except ModuleNotFoundError:
            from place_registry import PlaceRegistry
            from place_repository_postgres import PostgresPlaceRepository

        sslmode = env.get("ANWANI_DATABASE_SSLMODE", "require")
        if sslmode not in {"require", "verify-ca", "verify-full", "disable"}:
            raise RuntimeError("ANWANI_DATABASE_SSLMODE is invalid")

        def connection_factory():
            return psycopg_module.connect(database_url, sslmode=sslmode)

        repository = PostgresPlaceRepository(connection_factory)
        place_service = PlaceRegistry(repository)
        if env.get("ANWANI_PLACE_CREATION_SCHEMA_READY", "").lower() == "true":
            place_registry = place_service
        else:
            class ReadOnlyPlaceRegistry:
                def get_place(self, principal, place_id):
                    return place_service.get_place(principal, place_id)
            place_registry = ReadOnlyPlaceRegistry()
        if env.get("ANWANI_ADDRESS_SCHEMA_READY", "").lower() == "true" and env.get("ANWANI_DATASET_RELEASE"):
            address_repository = repository

    return create_app(
        client_credentials=credentials,
        place_registry=place_registry,
        address_repository=address_repository,
        address_dataset_release=env.get("ANWANI_DATASET_RELEASE"),
    )


def main():
    from wsgiref.simple_server import make_server

    host = os.environ.get("ANWANI_API_HOST", "127.0.0.1")
    port = int(os.environ.get("ANWANI_API_PORT", "8080"))
    app = create_app_from_environment()
    with make_server(host, port, app) as server:
        print(f"Anwani API listening on http://{host}:{port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
