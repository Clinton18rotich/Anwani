import unittest

from scripts.reverse_geocoding import ReverseGeocodingError, reverse_geocode
from scripts.place_registry import Principal

BOX = [[35.0, -1.0], [36.0, -1.0], [36.0, 0.0], [35.0, 0.0], [35.0, -1.0]]

def place(ref, name, latitude=-0.5, longitude=35.5, **changes):
    value = {
        "source_ref": "SRC-100",
        "source_record_ref": ref,
        "source_name": name,
        "source_namespace": "poi_reference",
        "record_classification": "market",
        "source_release": "2026.1",
        "privacy_class": "public_listing",
        "latitude": latitude,
        "longitude": longitude,
        "valid_from": "2020-01-01",
        "valid_to": None,
    }
    value.update(changes)
    return value

def boundary():
    return {
        "source_ref": "SRC-001", "source_record_ref": "county-1",
        "namespace": "constitutional_administration", "classification": "county",
        "source_release": "2026.1", "valid_from": "2010-08-27",
        "valid_to": None, "geometry": {"type": "Polygon", "coordinates": [BOX]},
    }

class ReverseGeocodingTests(unittest.TestCase):
    def test_returns_admin_context_and_nearby_places_with_provenance(self):
        result = reverse_geocode(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
            as_of_date="2026-12-19", boundaries=[boundary()],
            place_points=[place("market-1", "Central Market", horizontal_accuracy_m=8)],
        )
        self.assertEqual(result["administrative_resolution"], "single_candidate")
        self.assertEqual(result["administrative_areas"][0]["source_release"], "2026.1")
        self.assertEqual(result["nearby_places"][0]["name"], "Central Market")
        self.assertEqual(result["nearby_places"][0]["reported_accuracy_buffer_m"], 13)
        self.assertFalse(result["coverage_complete"])
        self.assertFalse(result["entrance_resolved"])
        self.assertNotIn("latitude", result["nearby_places"][0])

    def test_private_places_are_excluded_by_default(self):
        result = reverse_geocode(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
            as_of_date="2026-12-19", boundaries=[],
            place_points=[place("home-1", "Private Home", privacy_class="private_residential")],
        )
        self.assertEqual(result["nearby_place_count"], 0)

    def test_private_results_require_explicit_scope(self):
        kwargs = dict(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
            as_of_date="2026-12-19", boundaries=[],
            place_points=[place("home-1", "Private Home", privacy_class="private_residential")],
            include_private=True,
        )
        with self.assertRaises(ReverseGeocodingError):
            reverse_geocode(**kwargs)
        result = reverse_geocode(**kwargs, principal=Principal("test-principal", frozenset({"places:private:read"})))
        self.assertEqual(result["nearby_place_count"], 1)

    def test_expired_places_are_not_returned(self):
        result = reverse_geocode(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
            as_of_date="2026-12-19", boundaries=[],
            place_points=[place("old", "Old Market", valid_to="2020-12-31")],
        )
        self.assertEqual(result["nearby_place_count"], 0)

    def test_radius_and_limit_bound_results(self):
        records = [place("near", "Near"), place("far", "Far", latitude=-0.7, longitude=35.7)]
        result = reverse_geocode(
            latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
            as_of_date="2026-12-19", boundaries=[], place_points=records,
            radius_m=1000, limit=1,
        )
        self.assertEqual(result["nearby_place_count"], 1)
        self.assertEqual(result["nearby_total_matches"], 1)
        self.assertFalse(result["has_more_nearby_places"])

    def test_duplicate_source_record_is_rejected(self):
        item = place("dup", "Same")
        with self.assertRaises(ReverseGeocodingError):
            reverse_geocode(
                latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
                as_of_date="2026-12-19", boundaries=[], place_points=[item, item],
            )

    def test_invalid_privacy_and_coordinates_are_rejected(self):
        with self.assertRaises(ReverseGeocodingError):
            reverse_geocode(
                latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
                as_of_date="2026-12-19", boundaries=[],
                place_points=[place("x", "Unknown", privacy_class="mystery")],
            )
        with self.assertRaises(ReverseGeocodingError):
            reverse_geocode(
                latitude=-0.5, longitude=35.5, horizontal_accuracy_m=5,
                as_of_date="2026-12-19", boundaries=[],
                place_points=[place("x", "Bad", latitude=100)],
            )

    def test_invalid_limit_is_rejected(self):
        with self.assertRaises(ReverseGeocodingError):
            reverse_geocode(
                latitude=0, longitude=35, horizontal_accuracy_m=5,
                as_of_date="2026-12-19", boundaries=[], limit=0,
            )

if __name__ == "__main__":
    unittest.main()
