import json
import unittest
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from scripts.private_spatial_payload_reader import (
    AesGcmPrivateFieldReader, PrivatePayloadUnavailable,
)


class PayloadRepository:
    def __init__(self, envelope):
        self.envelope = envelope
        self.calls = []

    def get_private_payload(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["payload_kind"] != self.envelope["payload_kind"]:
            return None
        return dict(self.envelope)


class PrivateSpatialPayloadReaderTests(unittest.TestCase):
    def setUp(self):
        self.key = b"k" * 32
        self.envelope = {
            "payload_id": str(uuid4()), "address_id": "ANW-PLACE-1",
            "address_version": 2, "feature_id": "private-feature-1",
            "feature_version": 4, "payload_kind": "precise_point",
            "nonce": b"n" * 12, "algorithm": "AES-256-GCM",
            "key_reference": "kms/anwani/private-location",
            "key_version": "v7", "associated_data_version": 1,
        }
        aad = AesGcmPrivateFieldReader._associated_data(self.envelope)
        encrypted = AESGCM(self.key).encrypt(
            self.envelope["nonce"], json.dumps({"lat": -0.7, "lon": 35.2}).encode(), aad
        )
        self.envelope["ciphertext"] = encrypted[:-16]
        self.envelope["authentication_tag"] = encrypted[-16:]
        self.repository = PayloadRepository(self.envelope)
        self.key_calls = []
        self.reader = AesGcmPrivateFieldReader(
            payload_repository=self.repository,
            key_resolver=self.resolve_key,
        )

    def resolve_key(self, **kwargs):
        self.key_calls.append(kwargs)
        return self.key

    def test_decrypts_only_authorised_exact_version_field(self):
        result = self.reader(
            address_id="ANW-PLACE-1", address_version=2,
            fields=("precise_point",),
            grant={"address_id": "ANW-PLACE-1", "address_version": 2,
                   "fields": ["precise_point"]},
        )
        self.assertEqual(result, {"precise_point": {"lat": -0.7, "lon": 35.2}})
        self.assertEqual(self.repository.calls, [{
            "address_id": "ANW-PLACE-1", "address_version": 2,
            "payload_kind": "precise_point",
        }])
        self.assertEqual(self.key_calls[0]["key_version"], "v7")

    def test_rejects_payload_from_other_place_version_before_decryption(self):
        with self.assertRaises(PrivatePayloadUnavailable):
            self.reader(
                address_id="ANW-PLACE-1", address_version=3,
                fields=("precise_point",),
                grant={"address_id": "ANW-PLACE-1", "address_version": 2,
                       "fields": ["precise_point"]},
            )
        self.assertEqual(self.key_calls, [])

    def test_rejects_fields_not_bound_to_grant(self):
        with self.assertRaises(PrivatePayloadUnavailable):
            self.reader(
                address_id="ANW-PLACE-1", address_version=2,
                fields=("access_instructions",),
                grant={"address_id": "ANW-PLACE-1", "address_version": 2,
                       "fields": ["precise_point"]},
            )
        self.assertEqual(self.key_calls, [])

    def test_authentication_failure_fails_closed(self):
        self.envelope["ciphertext"] = self.envelope["ciphertext"][:-1] + b"x"
        with self.assertRaises(PrivatePayloadUnavailable):
            self.reader(
                address_id="ANW-PLACE-1", address_version=2,
                fields=("precise_point",),
                grant={"address_id": "ANW-PLACE-1", "address_version": 2,
                       "fields": ["precise_point"]},
            )

    def test_invalid_key_length_is_rejected(self):
        self.reader.resolve_key = lambda **kwargs: b"short"
        with self.assertRaises(PrivatePayloadUnavailable):
            self.reader(
                address_id="ANW-PLACE-1", address_version=2,
                fields=("precise_point",),
                grant={"address_id": "ANW-PLACE-1", "address_version": 2,
                       "fields": ["precise_point"]},
            )


if __name__ == "__main__":
    unittest.main()
