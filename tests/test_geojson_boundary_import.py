import json
import unittest
from scripts.geojson_boundary_import import MAX_BYTES, GeoJSONIntakeError, validate_feature_collection

KNOWN = {"SRC-001", "SRC-002"}


def feature(record="MAP-001"):
    return {"type": "Feature", "properties": {
        "source_ref": "SRC-001", "source_record_ref": record,
        "effective_from": "2000-01-01", "effective_to": "2020-12-31"
    }, "geometry": {"type": "Polygon", "coordinates": [[
        [36.0, -1.0], [36.1, -1.0], [36.1, -1.1], [36.0, -1.0]
    ]]}}
def payload(features=None, extra=None):
    doc = {"type": "FeatureCollection", "features": [feature()] if features is None else features}
    doc.update(extra or {})
    return json.dumps(doc).encode()


def run(data=None, **kwargs):
    args = dict(known_sources=KNOWN, licence_status="permission_required",
                licence_evidence_ref="AEV-LIC-001", source_release="county-map-2024",
                captured_at="2026-12-19T10:00:00Z")
    args.update(kwargs)
    return validate_feature_collection(payload() if data is None else data, **args)


class GeoJSONBoundaryIntakeTests(unittest.TestCase):
    def test_valid_feature_is_quarantined_and_never_promoted(self):
        result = run()
        row = result["features"][0]
        self.assertEqual(row["status"], "quarantined_candidate")
        self.assertFalse(row["topology_validated"])
        self.assertFalse(row["permanent_anwani_id_assigned"])
        self.assertEqual(row["crs"], "EPSG:4326")

    def test_unregistered_source_rejected(self):
        row = feature()
        row["properties"]["source_ref"] = "SRC-999"
        with self.assertRaises(GeoJSONIntakeError):
            run(payload([row]))

    def test_unclosed_ring_rejected(self):
        row = feature()
        row["geometry"]["coordinates"][0][-1] = [36.2, -1.2]
        with self.assertRaisesRegex(GeoJSONIntakeError, "closed"):
            run(payload([row]))

    def test_out_of_range_coordinates_rejected(self):
        row = feature()
        row["geometry"]["coordinates"][0][0] = [361, -1]
        with self.assertRaises(GeoJSONIntakeError):
            run(payload([row]))

    def test_duplicate_source_record_rejected(self):
        with self.assertRaisesRegex(GeoJSONIntakeError, "duplicates"):
            run(payload([feature(), feature()]))

    def test_legacy_crs_member_rejected(self):
        with self.assertRaisesRegex(GeoJSONIntakeError, "crs"):
            run(payload(extra={"crs": {"type": "name"}}))

    def test_missing_licence_evidence_rejected(self):
        with self.assertRaises(GeoJSONIntakeError):
            run(licence_evidence_ref="")

    def test_naive_timestamp_rejected(self):
        with self.assertRaises(GeoJSONIntakeError):
            run(captured_at="2026-12-19T10:00:00")

    def test_reversed_effective_dates_rejected(self):
        row = feature()
        row["properties"]["effective_from"] = "2022-01-01"
        with self.assertRaises(GeoJSONIntakeError):
            run(payload([row]))

    def test_payload_limit_enforced(self):
        with self.assertRaises(GeoJSONIntakeError):
            run(b" " * (50 * 1024 * 1024 + 1))


    def test_fourth_coordinate_ordinate_rejected(self):
        row = feature()
        row["geometry"]["coordinates"][0][0] = [36.0, -1.0, 10.0, 99.0]
        with self.assertRaisesRegex(GeoJSONIntakeError, "optional altitude"):
            run(payload([row]))

    def test_three_dimensional_position_allowed(self):
        row = feature()
        row["geometry"]["coordinates"][0] = [
            [36.0, -1.0, 10.0], [36.1, -1.0, 11.0],
            [36.1, -1.1, 12.0], [36.0, -1.0, 10.0]
        ]
        self.assertEqual(run(payload([row]))["feature_count"], 1)

    def test_consecutive_duplicate_positions_rejected(self):
        row = feature()
        row["geometry"]["coordinates"][0] = [
            [36.0, -1.0], [36.1, -1.0], [36.1, -1.0],
            [36.1, -1.1], [36.0, -1.0]
        ]
        with self.assertRaisesRegex(GeoJSONIntakeError, "consecutive duplicate"):
            run(payload([row]))

    def test_zero_area_ring_rejected(self):
        row = feature()
        row["geometry"]["coordinates"][0] = [
            [36.0, -1.0], [36.1, -1.0], [36.2, -1.0], [36.0, -1.0]
        ]
        with self.assertRaisesRegex(GeoJSONIntakeError, "zero planar area"):
            run(payload([row]))

    def test_max_bytes_configuration_is_bounded(self):
        for invalid in (0, -1, True, MAX_BYTES + 1, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(GeoJSONIntakeError):
                    run(max_bytes=invalid)


if __name__ == "__main__":
    unittest.main()
