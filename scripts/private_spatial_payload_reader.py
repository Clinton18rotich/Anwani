"""Authenticated decryption adapter for private spatial payload envelopes.

The key resolver is expected to call a managed KMS/HSM and return the exact
32-byte AES key for the immutable key reference/version. No keys are cached,
logged, or stored by this module.
"""
from __future__ import annotations

import json


class PrivatePayloadUnavailable(RuntimeError):
    pass


class AesGcmPrivateFieldReader:
    def __init__(self, *, payload_repository, key_resolver):
        if not callable(getattr(payload_repository, "get_private_payload", None)):
            raise TypeError("payload_repository.get_private_payload is required")
        if not callable(key_resolver):
            raise TypeError("managed key_resolver is required")
        self.repository = payload_repository
        self.resolve_key = key_resolver

    @staticmethod
    def _associated_data(envelope):
        version = envelope["associated_data_version"]
        if version != 1:
            raise PrivatePayloadUnavailable("unsupported associated-data version")
        binding = {
            "associated_data_version": version,
            "place_id": envelope["address_id"],
            "place_version": envelope["address_version"],
            "feature_id": envelope["feature_id"],
            "feature_version": envelope["feature_version"],
            "payload_kind": envelope["payload_kind"],
            "key_reference": envelope["key_reference"],
            "key_version": envelope["key_version"],
        }
        return json.dumps(binding, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def __call__(self, *, address_id, address_version, fields, grant):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError as error:
            raise PrivatePayloadUnavailable("AES-GCM provider unavailable") from error
        if (not isinstance(fields, (tuple, list)) or not fields
                or grant.get("address_id") != address_id
                or grant.get("address_version") != address_version
                or any(field not in grant.get("fields", []) for field in fields)):
            raise PrivatePayloadUnavailable("private payload request is not bound to authorised grant")
        result = {}
        for field in fields:
            envelope = self.repository.get_private_payload(
                address_id=address_id, address_version=address_version,
                payload_kind=field,
            )
            if envelope is None or envelope["algorithm"] != "AES-256-GCM":
                raise PrivatePayloadUnavailable("private payload unavailable")
            key = self.resolve_key(
                key_reference=envelope["key_reference"],
                key_version=envelope["key_version"],
                purpose="anwani-private-spatial-decryption",
            )
            if not isinstance(key, bytes) or len(key) != 32:
                raise PrivatePayloadUnavailable("invalid managed key material")
            try:
                plaintext = AESGCM(key).decrypt(
                    envelope["nonce"],
                    envelope["ciphertext"] + envelope["authentication_tag"],
                    self._associated_data(envelope),
                )
                value = json.loads(plaintext.decode("utf-8"))
            except Exception as error:
                raise PrivatePayloadUnavailable("private payload authentication failed") from error
            if not isinstance(value, (dict, list, str, int, float, bool)) and value is not None:
                raise PrivatePayloadUnavailable("unsupported private payload format")
            result[field] = value
        return result
