import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from scripts.intake_geographic_dataset_package import (
    PackageIntakeError, intake_package,
)


def metadata(**overrides):
    value = {
        "release_id": "ANW-REL-TEST-0001",
        "dataset_name": "Test county boundaries",
        "dataset_version": "test-1",
        "source_ref": "SRC-001",
        "source_namespace": "national_government_register",
        "record_classification": "administrative_geography",
        "source_release": "custodian-release-1",
        "source_release_date": "2026-01-01",
        "media_type": "application/geo+json",
        "licence_status": "permission_required",
        "licence_evidence_ref": "LIC-TEST-1",
        "privacy_assessment": "pending_review",
    }
    value.update(overrides)
    return value


def intake(*args, **kwargs):
    kwargs.setdefault("known_sources", {"SRC-001"})
    return intake_package(*args, **kwargs)


class GeographicPackageIntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "received.geojson"
        self.payload = (
            b'{"type":"FeatureCollection","features":['
            b'{"type":"Feature","geometry":{"type":"Point","coordinates":[36.8,-0.4]},"properties":{"class":"school"}},'
            b'{"type":"Feature","geometry":{"type":"Point","coordinates":[37.0,-0.5]},"properties":{}}]}'
        )
        self.source.write_bytes(self.payload)
        self.storage = self.root / "private-store"

    def tearDown(self):
        self.temp.cleanup()

    def test_computes_digest_feature_count_and_stores_private_receipt(self):
        manifest = intake(self.source, self.storage, metadata())
        stored = self.storage / "ANW-REL-TEST-0001.package"
        self.assertEqual(manifest["sha256"], hashlib.sha256(self.payload).hexdigest())
        self.assertEqual(manifest["byte_size"], len(self.payload))
        self.assertEqual(manifest["feature_count"], 2)
        self.assertEqual(manifest["release_state"], "quarantined")
        self.assertEqual(manifest["storage_ref"], "private://ANW-REL-TEST-0001.package")
        self.assertEqual(stored.read_bytes(), self.payload)
        saved_manifest = self.storage / "ANW-REL-TEST-0001.manifest.json"
        self.assertTrue(saved_manifest.is_file())
        self.assertEqual(os.stat(saved_manifest).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.storage).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(stored).st_mode & 0o777, 0o600)

    def test_rejects_symbolic_link_in_storage_ancestor(self):
        real_parent = self.root / "real-parent"
        real_parent.mkdir()
        linked_parent = self.root / "linked-parent"
        linked_parent.symlink_to(real_parent, target_is_directory=True)
        unsafe_storage = linked_parent / "private-store"
        with self.assertRaisesRegex(PackageIntakeError, "symbolic links"):
            intake(self.source, unsafe_storage, metadata())
        self.assertFalse((real_parent / "private-store").exists())

    def test_rejects_symbolic_link_input(self):
        link = self.root / "linked.geojson"
        link.symlink_to(self.source)
        with self.assertRaisesRegex(PackageIntakeError, "non-symlink"):
            intake(link, self.storage, metadata())

    def test_rejects_non_regular_input(self):
        with self.assertRaisesRegex(PackageIntakeError, "regular"):
            intake(self.root, self.storage, metadata())

    def test_rejects_package_over_size_limit(self):
        with self.assertRaisesRegex(PackageIntakeError, "size limit"):
            intake(self.source, self.storage, metadata(), max_bytes=5)

    def test_rechecks_size_while_streaming(self):
        with self.assertRaisesRegex(PackageIntakeError, "size limit"):
            intake(self.source, self.storage, metadata(), max_bytes=len(self.payload) - 1)
        self.assertFalse((self.storage / "ANW-REL-TEST-0001.package").exists())

    def test_rejects_empty_package(self):
        self.source.write_bytes(b"")
        with self.assertRaisesRegex(PackageIntakeError, "empty"):
            intake(self.source, self.storage, metadata())

    def test_rejects_unsupported_media_type(self):
        with self.assertRaisesRegex(PackageIntakeError, "media_type"):
            intake(self.source, self.storage, metadata(media_type="text/plain"))

    def test_rejects_unregistered_source(self):
        with self.assertRaisesRegex(Exception, "source_ref"):
            intake(self.source, self.storage, metadata(), known_sources=set())

    def test_rejects_caller_supplied_computed_fields(self):
        with self.assertRaisesRegex(PackageIntakeError, "computed fields"):
            intake(self.source, self.storage, metadata(sha256="0" * 64))

    def test_rejects_caller_supplied_feature_count_for_geojson(self):
        with self.assertRaisesRegex(PackageIntakeError, "computed fields"):
            intake(self.source, self.storage, metadata(feature_count=1))

    def test_rejects_duplicate_release_id_without_overwriting(self):
        intake(self.source, self.storage, metadata())
        self.source.write_bytes(b"changed")
        with self.assertRaisesRegex(PackageIntakeError, "already"):
            intake(self.source, self.storage, metadata())
        self.assertEqual(
            (self.storage / "ANW-REL-TEST-0001.package").read_bytes(),
            self.payload,
        )

    def test_rejects_invalid_geojson_and_cleans_package(self):
        self.source.write_text(
            '{"type":"FeatureCollection","features":[{"type":"Feature",'
            '"geometry":{"type":"Point","coordinates":[999,0]}}]}'
        )
        with self.assertRaisesRegex(Exception, "WGS84"):
            intake(self.source, self.storage, metadata())
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_rejects_unclosed_polygon_ring(self):
        self.source.write_text(
            '{"type":"FeatureCollection","features":[{"type":"Feature",'
            '"geometry":{"type":"Polygon","coordinates":[[[36,-1],[37,-1],[37,0],[36,0]]]}}]}'
        )
        with self.assertRaisesRegex(Exception, "rings must be closed"):
            intake(self.source, self.storage, metadata())
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_rejects_personal_data_property_names(self):
        self.source.write_text(
            '{"type":"FeatureCollection","features":[{"type":"Feature",'
            '"geometry":{"type":"Point","coordinates":[36.8,-0.4]},'
            '"properties":{"national_id":"123"}}]}'
        )
        with self.assertRaisesRegex(Exception, "personal-data"):
            intake(self.source, self.storage, metadata())
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_rejects_nested_personal_data_property_names(self):
        self.source.write_text(
            '{"type":"FeatureCollection","features":[{"type":"Feature",'
            '"geometry":{"type":"Point","coordinates":[36.8,-0.4]},'
            '"properties":{"contact":{"phone":"0700000000"}}}]}'
        )
        with self.assertRaisesRegex(Exception, "personal-data"):
            intake(self.source, self.storage, metadata())
        self.assertEqual(list(self.storage.iterdir()), [])

    def test_rejects_bad_release_metadata_and_cleans_partial_file(self):
        with self.assertRaises(Exception):
            intake(self.source, self.storage, metadata(dataset_name=""))
        self.assertEqual(
            [p.name for p in self.storage.iterdir()] if self.storage.exists() else [],
            [],
        )


if __name__ == "__main__":
    unittest.main()
