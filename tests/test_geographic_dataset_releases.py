import unittest

from scripts.validate_geographic_dataset_releases import (
    ReleaseManifestError, validate_release, validate_registry,
)


def release(**overrides):
    item = {
        "release_id": "ANW-REL-COUNTIES-001",
        "dataset_name": "County boundaries",
        "dataset_version": "2026.1",
        "source_ref": "SRC-001",
        "source_namespace": "national_government_register",
        "record_classification": "administrative_geography",
        "source_release": "official-release-2026",
        "source_release_date": "2026-01-01",
        "sha256": "a" * 64,
        "byte_size": 1024,
        "feature_count": 47,
        "media_type": "application/geo+json",
        "received_at": "2026-12-19T12:00:00Z",
        "storage_ref": "private://anwani/packages/counties-2026.geojson",
        "licence_status": "permission_required",
        "licence_evidence_ref": "LIC-001",
        "privacy_assessment": "pending_review",
        "release_state": "quarantined",
        "national_coverage_claimed": False,
    }
    item.update(overrides)
    return item


class GeographicDatasetReleaseTests(unittest.TestCase):
    def test_quarantined_release_preserves_provenance(self):
        self.assertEqual(validate_release(release(), {"SRC-001"}), release())

    def test_unknown_source_rejected(self):
        with self.assertRaisesRegex(ReleaseManifestError, "source_ref"):
            validate_release(release(), set())

    def test_invalid_digest_rejected(self):
        with self.assertRaisesRegex(ReleaseManifestError, "SHA-256"):
            validate_release(release(sha256="bad"), {"SRC-001"})

    def test_naive_timestamp_rejected(self):
        with self.assertRaisesRegex(ReleaseManifestError, "include a timezone"):
            validate_release(release(received_at="2026-12-19T12:00:00"), {"SRC-001"})

    def test_storage_traversal_rejected(self):
        with self.assertRaisesRegex(ReleaseManifestError, "private://"):
            validate_release(release(storage_ref="private://packages/../secret"), {"SRC-001"})

    def test_publication_requires_redistribution_permission(self):
        item = release(
            release_state="approved_for_publication",
            source_review_ref="REV-SOURCE-1",
            reviewed_by="reviewer-1",
            reviewed_at="2026-12-19T12:00:00Z",
            publication_review_ref="REV-PUBLIC-1",
            privacy_assessment="public_source_reviewed",
        )
        with self.assertRaisesRegex(ReleaseManifestError, "redistribution"):
            validate_release(item, {"SRC-001"})

    def test_approved_internal_release_requires_reviewer(self):
        with self.assertRaisesRegex(ReleaseManifestError, "source review"):
            validate_release(release(release_state="approved_for_internal_use"), {"SRC-001"})

    def test_prohibited_household_data_rejected(self):
        with self.assertRaisesRegex(ReleaseManifestError, "prohibited"):
            validate_release(release(detected_data_classes=["identifiable_household_coordinates"]), {"SRC-001"})

    def test_national_coverage_cannot_be_claimed_while_quarantined(self):
        with self.assertRaisesRegex(ReleaseManifestError, "national coverage"):
            validate_release(release(national_coverage_claimed=True), {"SRC-001"})

    def test_registry_count_and_duplicate_ids(self):
        registry = {"registry": "Anwani Geographic Dataset Releases", "release_count": 1, "releases": [release()]}
        self.assertEqual(validate_registry(registry, {"SRC-001"}), 1)
        registry["releases"].append(release())
        registry["release_count"] = 2
        with self.assertRaisesRegex(ReleaseManifestError, "duplicate"):
            validate_registry(registry, {"SRC-001"})


if __name__ == "__main__":
    unittest.main()
