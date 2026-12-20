import hashlib
import json
import unittest
from pathlib import Path

from scripts.anwani_api import create_app, create_app_from_environment


ROOT = Path(__file__).resolve().parents[1]
TOKEN = "local-development-client-token"
TOKEN_B = "second-independent-platform-token"
TOKEN_B_HASH = hashlib.sha256(TOKEN_B.encode()).hexdigest()
TOKEN_HASH = hashlib.sha256(TOKEN.encode()).hexdigest()


class AnwaniCountyApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(token_hash=TOKEN_HASH)

    def request(self, path, *, method="GET", authorization=None, body=None, headers=None):
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path.split("?", 1)[0],
            "QUERY_STRING": path.split("?", 1)[1] if "?" in path else "",
            "HTTP_AUTHORIZATION": authorization or "",
        }
        for key, value in (headers or {}).items():
            environ["HTTP_" + key.upper().replace("-", "_")] = value
        if body is not None:
            encoded = json.dumps(body).encode("utf-8")
            import io
            environ["wsgi.input"] = io.BytesIO(encoded)
            environ["CONTENT_LENGTH"] = str(len(encoded))
            environ["CONTENT_TYPE"] = "application/json"
        body = b"".join(self.app(environ, start_response))
        return captured["status"], captured["headers"], json.loads(body)




    def test_reverse_geocoding_uses_post_body_and_bound_service(self):
        calls = []
        def reverse_service(**kwargs):
            calls.append(kwargs)
            return {"nearby_places": [], "administrative_candidates": [], "identity_assigned": False}

        self.app = create_app(
            client_credentials=[{
                "client_id": "reverse-geo",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:geocode:read"],
                "active": True,
            }],
            reverse_geocoding_service=reverse_service,
        )
        status, headers, body = self.request(
            "/v1/geocode/reverse", method="POST", authorization=f"Bearer {TOKEN}",
            body={
                "latitude": -0.8, "longitude": 35.3, "horizontal_accuracy_m": 25,
                "as_of_date": "2026-12-20", "radius_m": 1000,
            },
        )
        self.assertEqual(status, "200 OK")
        self.assertFalse(body["data"]["identity_assigned"])
        self.assertEqual(calls[0]["latitude"], -0.8)
        self.assertEqual(calls[0]["longitude"], 35.3)
        self.assertEqual(calls[0]["principal"].principal_ref, "reverse-geo")
        self.assertEqual(headers["Cache-Control"], "private, no-store")

    def test_reverse_geocoding_rejects_unapproved_body_fields(self):
        self.app = create_app(
            client_credentials=[{
                "client_id": "reverse-geo",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:geocode:read"],
                "active": True,
            }],
            reverse_geocoding_service=lambda **kwargs: {"nearby_places": []},
        )
        status, _, body = self.request(
            "/v1/geocode/reverse", method="POST", authorization=f"Bearer {TOKEN}",
            body={"latitude": -0.8, "longitude": 35.3, "tenantId": "attacker-tenant"},
        )
        self.assertEqual(status, "400 Bad Request")
        self.assertEqual(body["error"]["code"], "INVALID_GEOCODING_REQUEST")

    def test_forward_geocoding_requires_scope_and_uses_private_data_controls(self):
        class FakeGeocoder:
            def __init__(self):
                self.calls = []
            def search(self, query, **kwargs):
                self.calls.append((query, kwargs))
                return {"results": [], "decision": "candidate_discovery_only"}

        geocoder = FakeGeocoder()
        self.app = create_app(
            client_credentials=[{
                "client_id": "geo-client",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:geocode:read"],
                "active": True,
            }],
            forward_geocoding_service=geocoder,
        )
        status, headers, body = self.request(
            "/v1/geocode/forward", method="POST", authorization=f"Bearer {TOKEN}",
            body={"query": "Waigeri", "as_of_date": "2026-12-20"},
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["data"]["decision"], "candidate_discovery_only")
        self.assertEqual(geocoder.calls[0][0], "Waigeri")
        self.assertFalse(geocoder.calls[0][1]["include_restricted"])
        self.assertEqual(geocoder.calls[0][1]["principal"].principal_ref, "geo-client")
        self.assertEqual(headers["Cache-Control"], "private, no-store")

    def test_forward_geocoding_does_not_allow_private_search_without_explicit_scope(self):
        class FakeGeocoder:
            def search(self, query, **kwargs):
                from scripts.forward_geocoding import ForwardGeocodingError
                if kwargs["include_restricted"] and "places:private:read" not in kwargs["principal"].scopes:
                    raise ForwardGeocodingError("restricted geocoding requires an authenticated principal with places:private:read")
                return {"results": []}

        self.app = create_app(
            client_credentials=[{
                "client_id": "geo-public",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:geocode:read"],
                "active": True,
            }],
            forward_geocoding_service=FakeGeocoder(),
        )
        status, _, body = self.request(
            "/v1/geocode/forward", method="POST", authorization=f"Bearer {TOKEN}",
            body={"query": "private farm", "as_of_date": "2026-12-20", "include_restricted": True},
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(body["error"]["code"], "INVALID_GEOCODING_REQUEST")

    def test_forward_geocoding_is_not_advertised_when_service_is_missing(self):
        status, headers, _ = self.request(
            "/v1/geocode/forward", method="POST", authorization=f"Bearer {TOKEN}",
            body={"query": "Waigeri", "as_of_date": "2026-12-20"},
        )
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(headers["Allow"], "GET")

    def test_place_creation_requires_scope_and_returns_idempotent_identity(self):
        class FakePlaceRegistry:
            def __init__(self):
                self.calls = []
            def create_candidate_idempotent(self, principal, payload, key):
                self.calls.append((principal, payload, key))
                return {
                    "place_id": "ANW-0123456789ABCDEF0123456789ABCDEF",
                    "record_version": 1,
                    "lifecycle_status": "candidate",
                    "privacy_class": "private_residential",
                    "verification_status": "UNASSESSED",
                    "idempotent_replay": len(self.calls) > 1,
                }

        registry = FakePlaceRegistry()
        self.app = create_app(
            client_credentials=[{
                "client_id": "place-writer",
                "token_sha256": TOKEN_HASH,
                "scopes": ["places:create"],
                "active": True,
            }],
            place_registry=registry,
        )
        payload = {
            "place_class": "rural.homestead",
            "names": [{"value": "Waigeri", "language": "en", "name_type": "local"}],
            "privacy_class": "private_residential",
        }
        status, headers, body = self.request(
            "/v1/places", method="POST", authorization=f"Bearer {TOKEN}",
            body=payload, headers={"idempotency-key": "place-create-001"},
        )
        self.assertEqual(status, "201 Created")
        self.assertEqual(body["data"]["place_id"], "ANW-0123456789ABCDEF0123456789ABCDEF")
        self.assertEqual(registry.calls[0][0].principal_ref, "place-writer")
        self.assertEqual(registry.calls[0][2], "place-create-001")
        self.assertEqual(headers["Cache-Control"], "private, no-store")

        status, _, replay = self.request(
            "/v1/places", method="POST", authorization=f"Bearer {TOKEN}",
            body=payload, headers={"idempotency-key": "place-create-001"},
        )
        self.assertEqual(status, "200 OK")
        self.assertTrue(replay["data"]["idempotent_replay"])

    def test_canonical_place_lookup_uses_geography_scope_and_returns_private_no_store_record(self):
        class FakePlaceRegistry:
            def __init__(self):
                self.calls = []
            def create_candidate_idempotent(self, principal, payload, key):
                return {}
            def get_place(self, principal, place_id):
                self.calls.append((principal, place_id))
                return {
                    "place_id": place_id,
                    "record_version": 3,
                    "place_class": "rural.homestead",
                    "lifecycle_status": "active",
                    "privacy_class": "public_reference",
                    "verification_status": "FIELD_CHECKED",
                    "names": [{"value": "Waigeri", "language": "en", "name_type": "local"}],
                }

        registry = FakePlaceRegistry()
        self.app = create_app(
            client_credentials=[{
                "client_id": "place-reader",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:places:read"],
                "active": True,
            }],
            place_registry=registry,
        )
        place_id = "ANW-0123456789ABCDEF0123456789ABCDEF"
        status, headers, body = self.request(
            "/v1/places/" + place_id, authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["data"]["record_version"], 3)
        self.assertEqual(registry.calls[0][0].principal_ref, "place-reader")
        self.assertEqual(registry.calls[0][1], place_id)
        self.assertEqual(headers["Cache-Control"], "private, no-store")

    def test_canonical_place_lookup_requires_its_own_scope(self):
        class FakePlaceRegistry:
            def create_candidate_idempotent(self, principal, payload, key):
                return {}
            def get_place(self, principal, place_id):
                raise AssertionError("scope denial must happen before repository lookup")

        self.app = create_app(
            client_credentials=[{
                "client_id": "county-only",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:counties:read"],
                "active": True,
            }],
            place_registry=FakePlaceRegistry(),
        )
        status, _, body = self.request(
            "/v1/places/ANW-0123456789ABCDEF0123456789ABCDEF",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(body["error"]["code"], "PERMISSION_DENIED")

    def test_environment_configuration_mounts_postgres_place_and_versioned_address_capabilities(self):
        class FakePsycopg:
            @staticmethod
            def connect(database_url, sslmode):
                raise AssertionError("connection is lazy until a repository operation")

        self.app = create_app_from_environment({
            "ANWANI_SERVICE_CLIENT_ID": "chukua-service",
            "ANWANI_SERVICE_API_TOKEN": "a" * 48,
            "ANWANI_DATABASE_URL": "postgresql://unused",
            "ANWANI_DATABASE_SSLMODE": "require",
            "ANWANI_DATASET_RELEASE": "kenya-addresses-v1",
            "ANWANI_ADDRESS_SCHEMA_READY": "true",
        }, psycopg_module=FakePsycopg)
        status, _, body = self.request(
            "/v1/capabilities", authorization=f"Bearer {'a' * 48}"
        )
        self.assertEqual(status, "200 OK")
        resource_ids = {resource["id"] for resource in body["data"]["available_resources"]}
        self.assertIn("place_identity", resource_ids)
        self.assertIn("address_resolution", resource_ids)

    def test_environment_configuration_requires_service_client_credentials_as_a_pair(self):
        with self.assertRaisesRegex(RuntimeError, "must be configured together"):
            create_app_from_environment({
                "ANWANI_SERVICE_CLIENT_ID": "chukua-service",
                "ANWANI_DATABASE_URL": "postgresql://unused",
            }, psycopg_module=object())

    def test_place_creation_is_unavailable_without_explicit_registry_adapter(self):
        status, headers, _ = self.request(
            "/v1/places", method="POST", authorization=f"Bearer {TOKEN}",
            body={"place_class": "rural.homestead"},
        )
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(headers["Allow"], "GET")

    def test_place_creation_denies_clients_without_places_create_scope(self):
        self.app = create_app(
            client_credentials=[{
                "client_id": "read-only",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:counties:read"],
                "active": True,
            }],
            place_registry=type("FakeRegistry", (), {
                "create_candidate_idempotent": lambda self, principal, payload, key: {}
            })(),
        )
        status, _, body = self.request(
            "/v1/places", method="POST", authorization=f"Bearer {TOKEN}",
            body={"place_class": "rural.homestead"},
            headers={"idempotency-key": "place-create-002"},
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(body["error"]["code"], "PERMISSION_DENIED")

    def test_health_is_public_and_has_no_store_cache_policy(self):
        status, headers, body = self.request("/healthz")
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["data"]["status"], "ok")
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_counties_requires_bearer_authentication(self):
        status, _, body = self.request("/v1/counties")
        self.assertEqual(status, "401 Unauthorized")
        self.assertEqual(body["error"]["code"], "ACCESS_DENIED")

    def test_counties_returns_versioned_provenance(self):
        status, headers, body = self.request(
            "/v1/counties?limit=2",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["meta"]["api_version"], "v1")
        self.assertEqual(body["meta"]["dataset_release"], "0.1.0")
        self.assertTrue(headers["Cache-Control"].startswith("private"))
        self.assertEqual(headers["Vary"], "Authorization")
        self.assertEqual(len(body["data"]["items"]), 2)
        first = body["data"]["items"][0]
        self.assertEqual(first["id"], "KG-CTY-0001")
        self.assertEqual(first["verification_status"], "verified")
        self.assertEqual(first["source_metadata"][0]["source_id"], "SRC-001")
        self.assertIsNotNone(body["data"]["next_cursor"])

    def test_cursor_paginates_without_duplicates(self):
        first_status, _, first = self.request(
            "/v1/counties?limit=20", authorization=f"Bearer {TOKEN}"
        )
        cursor = first["data"]["next_cursor"]
        second_status, _, second = self.request(
            f"/v1/counties?limit=20&cursor={cursor}",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(first_status, "200 OK")
        self.assertEqual(second_status, "200 OK")
        ids = [x["id"] for x in first["data"]["items"] + second["data"]["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 40)

    def test_single_county_lookup_returns_not_found_for_unknown_id(self):
        status, _, body = self.request(
            "/v1/counties/NOT-A-COUNTY", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "404 Not Found")
        self.assertEqual(body["error"]["code"], "NOT_FOUND")

    def test_provisional_code_namespace_is_not_misrepresented_as_county_identity(self):
        status, _, body = self.request(
            "/v1/counties/KG-CTY-0047", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["data"]["name"], "Nairobi City")
        self.assertNotIn("official_code", body["data"])

    def test_rejects_invalid_limit_and_unsupported_parameters(self):
        for path in ("/v1/counties?limit=0", "/v1/counties?unknown=x"):
            status, _, body = self.request(path, authorization=f"Bearer {TOKEN}")
            self.assertEqual(status, "400 Bad Request")
            self.assertEqual(body["error"]["code"], "INVALID_REQUEST")

    def test_rejects_wrong_bearer_token(self):
        status, _, body = self.request(
            "/v1/counties", authorization="Bearer incorrect"
        )
        self.assertEqual(status, "401 Unauthorized")
        self.assertEqual(body["error"]["code"], "ACCESS_DENIED")

    def test_method_is_restricted(self):
        status, headers, _ = self.request(
            "/v1/counties", method="POST", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(headers["Allow"], "GET")

    def test_signed_cursor_rejects_tampering(self):
        status, _, first = self.request(
            "/v1/counties?limit=1", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "200 OK")
        cursor = first["data"]["next_cursor"]
        replacement = "A" if cursor[-1] != "A" else "B"
        tampered = cursor[:-1] + replacement
        status, _, body = self.request(
            f"/v1/counties?limit=1&cursor={tampered}",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "400 Bad Request")
        self.assertEqual(body["error"]["code"], "INVALID_REQUEST")

    def test_authenticated_requests_are_rate_limited_and_window_resets(self):
        current = [0.0]
        self.app = create_app(
            token_hash=TOKEN_HASH,
            requests_per_minute=2,
            rate_window_seconds=10,
            clock=lambda: current[0],
        )
        for _ in range(2):
            status, _, _ = self.request("/v1/counties", authorization=f"Bearer {TOKEN}")
            self.assertEqual(status, "200 OK")
        status, headers, body = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "429 Too Many Requests")
        self.assertEqual(body["error"]["code"], "RATE_LIMITED")
        self.assertEqual(headers["Retry-After"], "10")
        current[0] = 10.0
        status, _, _ = self.request("/v1/counties", authorization=f"Bearer {TOKEN}")
        self.assertEqual(status, "200 OK")

    def test_request_id_is_returned_in_response_header(self):
        status, headers, body = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(headers["X-Request-ID"], body["meta"]["request_id"])

    def test_separate_platform_credentials_are_isolated_and_scoped(self):
        self.app = create_app(client_credentials=[
            {
                "client_id": "farmdirect",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:counties:read"],
                "active": True,
            },
            {
                "client_id": "logistics",
                "token_sha256": TOKEN_B_HASH,
                "scopes": ["geography:counties:read"],
                "active": True,
            },
        ])
        first_status, _, first = self.request(
            "/v1/counties?limit=1", authorization=f"Bearer {TOKEN}"
        )
        second_status, _, second = self.request(
            "/v1/counties?limit=1", authorization=f"Bearer {TOKEN_B}"
        )
        self.assertEqual(first_status, "200 OK")
        self.assertEqual(second_status, "200 OK")
        self.assertEqual(first["data"]["items"][0]["id"], second["data"]["items"][0]["id"])
        self.assertNotEqual(first["data"]["next_cursor"], second["data"]["next_cursor"])

    def test_inactive_client_and_missing_scope_are_rejected(self):
        self.app = create_app(client_credentials=[
            {
                "client_id": "paused-platform",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:counties:read"],
                "active": False,
            },
        ])
        status, _, body = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(body["error"]["code"], "CLIENT_NOT_ACTIVE")

        self.app = create_app(client_credentials=[
            {
                "client_id": "no-geography-access",
                "token_sha256": TOKEN_HASH,
                "scopes": ["geography:places:read"],
                "active": True,
            },
        ])
        status, _, body = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(body["error"]["code"], "PERMISSION_DENIED")

    def test_duplicate_client_ids_or_token_hashes_are_rejected(self):
        record = {
            "client_id": "platform-a",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:counties:read"],
            "active": True,
        }
        with self.assertRaisesRegex(ValueError, "must be unique"):
            create_app(client_credentials=[record, {**record, "client_id": "platform-b"}])


    def test_public_source_metadata_requires_its_own_scope_and_is_safely_projected(self):
        self.app = create_app(client_credentials=[{
            "client_id": "source-reader",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:sources:read"],
            "active": True,
        }])
        status, _, body = self.request(
            "/v1/sources/SRC-005", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(body["data"]["source_id"], "SRC-005")
        self.assertEqual(body["data"]["verification_status"], "document_verified_restricted")
        self.assertEqual(body["data"]["licensing"], "CC BY-NC-SA 4.0")
        self.assertEqual(body["data"]["commercial_use"], "permission_required")
        self.assertNotIn("url", body["data"])
        self.assertNotIn("notes", body["data"])

        county_status, _, county_body = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(county_status, "403 Forbidden")
        self.assertEqual(county_body["error"]["code"], "PERMISSION_DENIED")

    def test_public_source_list_uses_signed_pagination_and_source_not_found(self):
        self.app = create_app(client_credentials=[{
            "client_id": "source-reader",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:sources:read"],
            "active": True,
        }])
        first_status, _, first = self.request(
            "/v1/sources?limit=2", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(first_status, "200 OK")
        self.assertEqual(len(first["data"]["items"]), 2)
        self.assertEqual(first["data"]["items"][0]["source_id"], "SRC-001")
        cursor = first["data"]["next_cursor"]
        self.assertTrue(cursor)

        second_status, _, second = self.request(
            f"/v1/sources?limit=2&cursor={cursor}",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(second_status, "200 OK")
        first_ids = {item["source_id"] for item in first["data"]["items"]}
        second_ids = {item["source_id"] for item in second["data"]["items"]}
        self.assertFalse(first_ids.intersection(second_ids))

        missing_status, _, missing = self.request(
            "/v1/sources/SRC-UNKNOWN", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(missing_status, "404 Not Found")
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")


    def test_capabilities_discovery_is_public_and_does_not_overstate_available_services(self):
        status, headers, body = self.request("/v1/capabilities")
        self.assertEqual(status, "200 OK")
        self.assertEqual(headers["Cache-Control"], "no-store")
        data = body["data"]
        self.assertEqual(data["service_status"], "development_only")
        self.assertEqual(data["dataset_release"], "0.1.0")
        resources = {item["id"]: item for item in data["available_resources"]}
        self.assertIn("GET /v1/counties", resources["county_reference"]["endpoints"])
        self.assertIn("GET /v1/sources", resources["public_source_metadata"]["endpoints"])
        self.assertIn("geocoding", data["not_yet_available"])
        self.assertIn("routing", data["not_yet_available"])
        self.assertNotIn("GET /v1/geocode", resources["county_reference"]["endpoints"])


    def test_malformed_cursor_payloads_return_client_error_not_server_error(self):
        for cursor in ("W10", "bnVsbA", "eyJyZWxlYXNlIjoiMC4xLjAiLCJvZmZzZXQiOiJub3QtYW4taW50ZWdlciJ9"):
            status, _, body = self.request(
                f"/v1/counties?cursor={cursor}", authorization=f"Bearer {TOKEN}"
            )
            self.assertEqual(status, "400 Bad Request")
            self.assertEqual(body["error"]["code"], "INVALID_REQUEST")


    def test_configured_disclosure_handlers_mount_authenticated_post_routes(self):
        class Handlers:
            def create_grant(self, *, headers, body):
                return {"status": 201, "body": {"data": {"grant_id": "grant-1"}}}
            def read_location(self, *, headers, body):
                return {"status": 200, "body": {"data": {"precise_point": {"lat": -1.0}}}}
            def revoke_grant(self, *, headers, body):
                return {"status": 200, "body": {"data": {"status": "revoked"}}}

        self.app = create_app(token_hash=TOKEN_HASH, disclosure_handlers=Handlers())
        status, headers, body = self.request(
            "/v1/address-disclosures", method="POST",
            body={"consent_assertion": "signed"}, headers={"Idempotency-Key": "req-1"},
        )
        self.assertEqual(status, "201 Created")
        self.assertEqual(headers["Cache-Control"], "private, no-store")
        self.assertEqual(body["data"]["grant_id"], "grant-1")
        status, _, capabilities = self.request("/v1/capabilities")
        self.assertEqual(status, "200 OK")
        resources = {item["id"] for item in capabilities["data"]["available_resources"]}
        self.assertIn("private_address_disclosure", resources)

    def test_mounted_disclosure_route_rejects_oversized_and_wrong_content_type(self):
        class Handlers:
            create_grant = lambda self, **kwargs: {"status": 201, "body": {"data": {}}}
            read_location = create_grant
            revoke_grant = create_grant

        self.app = create_app(token_hash=TOKEN_HASH, disclosure_handlers=Handlers())
        import io
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        environ = {
            "REQUEST_METHOD": "POST", "PATH_INFO": "/v1/address-disclosures",
            "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": "16385",
            "wsgi.input": io.BytesIO(b"x" * 16385),
        }
        payload = b"".join(self.app(environ, start_response))
        self.assertEqual(captured["status"], "413 Content Too Large")
        self.assertEqual(json.loads(payload)["error"]["code"], "REQUEST_TOO_LARGE")

    def test_private_disclosure_is_not_advertised_or_exposed_as_an_endpoint(self):
        status, _, body = self.request("/v1/capabilities")
        self.assertEqual(status, "200 OK")
        resources = {item["id"] for item in body["data"]["available_resources"]}
        self.assertNotIn("private_address_disclosure", resources)
        self.assertNotIn("address_disclosure", resources)

        status, headers, body = self.request(
            "/v1/disclosures", method="POST", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(headers["Allow"], "GET")
        self.assertEqual(body["error"]["code"], "METHOD_NOT_ALLOWED")

    def test_address_resolution_is_not_advertised_without_repository(self):
        status, _, body = self.request("/v1/capabilities")
        self.assertEqual(status, "200 OK")
        resources = {item["id"] for item in body["data"]["available_resources"]}
        self.assertNotIn("address_resolution", resources)

    def test_exact_version_address_lookup_requires_own_scope_and_filters_private_fields(self):
        class AddressRepository:
            def __init__(self):
                self.calls = []

            def get_address_version(self, place_id, version):
                self.calls.append((place_id, version))
                return {
                    "destination_type": "farm_entrance",
                    "resolution_status": "provisional",
                    "description": "Registered farm entrance",
                    "county": "Bomet",
                    "sub_county": "Bomet Central",
                    "locality": "Example locality",
                    "dataset_release": "places-2026-12",
                    "provenance": {
                        "source_record_refs": ["SRC-001"],
                        "verification_status": "provisional",
                        "recorded_at": "2026-12-19T10:00:00+00:00",
                    },
                    "latitude": -1.2,
                    "longitude": 35.3,
                    "access_instructions": "Private gate",
                    "recipient_phone": "+254700000000",
                }

        repository = AddressRepository()
        self.app = create_app(client_credentials=[{
            "client_id": "chukua",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:addresses:read"],
            "active": True,
        }], address_repository=repository, address_dataset_release="places-2026-12")

        status, _, denied = self.request(
            "/v1/counties", authorization=f"Bearer {TOKEN}"
        )
        self.assertEqual(status, "403 Forbidden")
        self.assertEqual(denied["error"]["code"], "PERMISSION_DENIED")

        status, headers, body = self.request(
            "/v1/addresses/ANW-PLACE-001?version=3",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(headers["Cache-Control"], "private, no-store")
        self.assertEqual(repository.calls, [("ANW-PLACE-001", 3)])
        data = body["data"]
        self.assertEqual(data["address_id"], "ANW-PLACE-001")
        self.assertEqual(data["address_version"], 3)
        self.assertEqual(data["destination_type"], "farm_entrance")
        self.assertEqual(data["provenance"]["source_record_refs"], ["SRC-001"])
        serialized = json.dumps(data)
        self.assertNotIn("latitude", serialized)
        self.assertNotIn("longitude", serialized)
        self.assertNotIn("Private gate", serialized)
        self.assertNotIn("+254700000000", serialized)

        status, _, capabilities = self.request("/v1/capabilities")
        self.assertIn(
            "address_resolution",
            {item["id"] for item in capabilities["data"]["available_resources"]},
        )

    def test_address_lookup_requires_exact_version_and_returns_not_found_for_missing_history(self):
        class MissingAddressRepository:
            def get_address_version(self, place_id, version):
                return None

        self.app = create_app(client_credentials=[{
            "client_id": "chukua",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:addresses:read"],
            "active": True,
        }], address_repository=MissingAddressRepository(), address_dataset_release="places-2026-12")
        for path in (
            "/v1/addresses/ANW-PLACE-001",
            "/v1/addresses/ANW-PLACE-001?version=latest",
            "/v1/addresses/ANW-PLACE-001?version=0",
            "/v1/addresses/ANW-PLACE-001?version=2&version=3",
        ):
            status, _, body = self.request(path, authorization=f"Bearer {TOKEN}")
            self.assertEqual(status, "400 Bad Request")
            self.assertEqual(body["error"]["code"], "INVALID_REQUEST")

        status, _, body = self.request(
            "/v1/addresses/ANW-PLACE-001?version=2",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "404 Not Found")
        self.assertEqual(body["error"]["code"], "ADDRESS_VERSION_NOT_FOUND")

    def test_address_lookup_fails_closed_when_repository_is_unavailable(self):
        class BrokenAddressRepository:
            def get_address_version(self, place_id, version):
                raise RuntimeError("database credentials must not leak")

        self.app = create_app(client_credentials=[{
            "client_id": "chukua",
            "token_sha256": TOKEN_HASH,
            "scopes": ["geography:addresses:read"],
            "active": True,
        }], address_repository=BrokenAddressRepository(), address_dataset_release="places-2026-12")
        status, _, body = self.request(
            "/v1/addresses/ANW-PLACE-001?version=1",
            authorization=f"Bearer {TOKEN}",
        )
        self.assertEqual(status, "503 Service Unavailable")
        self.assertEqual(body["error"]["code"], "ADDRESS_LOOKUP_UNAVAILABLE")
        self.assertNotIn("credentials", json.dumps(body))


if __name__ == "__main__":
    unittest.main()


if __name__ == "__main__":
    unittest.main()


    def test_malformed_cursor_payloads_return_client_error_not_server_error(self):
        for cursor in ("W10", "bnVsbA", "eyJyZWxlYXNlIjoiMC4xLjAiLCJvZmZzZXQiOiJub3QtYW4taW50ZWdlciJ9"):
            status, _, body = self.request(
                f"/v1/counties?cursor={cursor}", authorization=f"Bearer {TOKEN}"
            )
            self.assertEqual(status, "400 Bad Request")
            self.assertEqual(body["error"]["code"], "INVALID_REQUEST")
