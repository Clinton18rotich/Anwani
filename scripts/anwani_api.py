"""Read-only, provenance-aware Anwani county reference API (WSGI, stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import uuid
from pathlib import Path
from urllib.parse import unquote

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


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _cursor_encode(offset: int, release: str) -> str:
    raw = _json_bytes({"offset": offset, "release": release})
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _cursor_decode(value: str, release: str) -> int:
    if not value or len(value) > 256 or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid continuation cursor")
    padded = value + ("=" * (-len(value) % 4))
    payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    if not isinstance(payload, dict):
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
):
    counties_path = Path(counties_path or ROOT / "data/master/counties.json")
    sources_path = Path(sources_path or ROOT / "data/metadata/sources.json")
    token_hash = token_hash if token_hash is not None else os.environ.get("ANWANI_API_TOKEN_SHA256", "")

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

    def response(start_response, status, payload, headers=None):
        body = _json_bytes(payload)
        base_headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "private, max-age=300, stale-while-revalidate=3600"),
            ("Vary", "Authorization"),
            ("X-Content-Type-Options", "nosniff"),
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

        if method != "GET":
            return response(start_response, "405 Method Not Allowed", {
                "error": {"code": "METHOD_NOT_ALLOWED", "message": "Only GET is supported.", "request_id": request_id}
            }, [("Allow", "GET"), ("Cache-Control", "no-store")])

        if not token_hash or not re.fullmatch(r"[0-9a-fA-F]{64}", token_hash):
            return response(start_response, "503 Service Unavailable", {
                "error": {"code": "SERVICE_NOT_CONFIGURED", "message": "API client authentication is not configured.", "request_id": request_id}
            }, [("Cache-Control", "no-store")])

        authorization = environ.get("HTTP_AUTHORIZATION", "")
        scheme, _, supplied = authorization.partition(" ")
        if scheme.lower() != "bearer" or not supplied or len(supplied) > 4096:
            supplied = ""
        supplied_hash = hashlib.sha256(supplied.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(supplied_hash, token_hash.lower()):
            return response(start_response, "401 Unauthorized", {
                "error": {"code": "ACCESS_DENIED", "message": "Valid client authentication is required.", "request_id": request_id}
            }, [("WWW-Authenticate", "Bearer"), ("Cache-Control", "no-store")])

        meta = {
            "api_version": "v1",
            "dataset_release": release,
            "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "request_id": request_id,
        }

        if path == "/v1/counties":
            query = environ.get("QUERY_STRING", "")
            params = {}
            for part in query.split("&") if query else []:
                key, _, value = part.partition("=")
                if key in params:
                    return response(start_response, "400 Bad Request", {
                        "error": {"code": "INVALID_REQUEST", "message": "Duplicate query parameter.", "request_id": request_id}
                    }, [("Cache-Control", "no-store")])
                params[key] = value
            if set(params) - {"limit", "cursor"}:
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Unsupported query parameter.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            try:
                limit = int(params.get("limit", "50"))
                if not 1 <= limit <= 100:
                    raise ValueError
                offset = _cursor_decode(params["cursor"], release) if "cursor" in params else 0
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                return response(start_response, "400 Bad Request", {
                    "error": {"code": "INVALID_REQUEST", "message": "Invalid limit or continuation cursor.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            ordered = sorted(counties, key=lambda item: item["constitutional_schedule_order"])
            page = ordered[offset:offset + limit]
            next_offset = offset + len(page)
            next_cursor = _cursor_encode(next_offset, release) if next_offset < len(ordered) else None
            records = [_public_county(item, sources) for item in page]
            return response(start_response, "200 OK", {
                "data": {"items": records, "next_cursor": next_cursor},
                "meta": meta,
            })

        match = re.fullmatch(r"/v1/counties/([^/]+)", path)
        if match:
            county_id = unquote(match.group(1))
            county = next((item for item in counties if item["county_id"] == county_id), None)
            if county is None:
                return response(start_response, "404 Not Found", {
                    "error": {"code": "NOT_FOUND", "message": "County reference was not found.", "request_id": request_id}
                }, [("Cache-Control", "no-store")])
            return response(start_response, "200 OK", {
                "data": _public_county(county, sources),
                "meta": meta,
            })

        return response(start_response, "404 Not Found", {
            "error": {"code": "NOT_FOUND", "message": "Endpoint was not found.", "request_id": request_id}
        }, [("Cache-Control", "no-store")])

    return app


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


def main():
    from wsgiref.simple_server import make_server

    host = os.environ.get("ANWANI_API_HOST", "127.0.0.1")
    port = int(os.environ.get("ANWANI_API_PORT", "8080"))
    app = create_app()
    with make_server(host, port, app) as server:
        print(f"Anwani API listening on http://{host}:{port}")
        server.serve_forever()


if __name__ == "__main__":
    main()
