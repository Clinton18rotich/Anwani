import unittest

from scripts.forward_geocoding import ForwardGeocodingError, ForwardGeocodingService
from scripts.place_registry import Principal

def record(ref, name, **changes):
    value = {
        "source_ref": "SRC-200", "source_record_ref": ref,
        "source_name": name, "source_namespace": "poi_reference",
        "record_classification": "market", "source_release": "2026.1",
        "source_status": "published", "privacy_class": "public_listing",
        "discoverability": "public", "aliases": [],
        "latitude": -0.5, "longitude": 35.5, "horizontal_accuracy_m": 12,
        "valid_from": "2020-01-01", "valid_to": None,
        "coordinate_source_ref": "SRC-GPS-1", "coordinate_method": "field_gps",
    }
    value.update(changes)
    return value

class ForwardGeocodingTests(unittest.TestCase):
    def test_name_returns_candidate_coordinate_and_provenance(self):
        service = ForwardGeocodingService([record("market-1", "Kapsimotwa Market", aliases=["Kapsimotwa"] )])
        result = service.search("Kapsimotwa", as_of_date="2026-12-19")
        self.assertEqual(result["resolution"], "single_candidate")
        hit = result["results"][0]
        self.assertEqual(hit["location"]["coordinate_reference_system"], "EPSG:4326")
        self.assertEqual(hit["location"]["coordinate_source_ref"], "SRC-GPS-1")
        self.assertEqual(hit["place"]["name"], "Kapsimotwa Market")
        self.assertFalse(hit["address_verified"])
        self.assertFalse(hit["entrance_resolved"])

    def test_multiple_same_name_records_are_ambiguous_not_merged(self):
        first = record("market-1", "Central Market")
        second = record("market-2", "Central Market", source_ref="SRC-201", longitude=36.0)
        result = ForwardGeocodingService([first, second]).search("Central Market", as_of_date="2026-12-19")
        self.assertEqual(result["resolution"], "ambiguous")
        self.assertEqual(result["result_count"], 2)
        self.assertEqual({item["source"]["source_ref"] for item in result["results"]}, {"SRC-200", "SRC-201"})

    def test_private_places_are_not_searchable_by_default(self):
        service = ForwardGeocodingService([
            record("home-1", "Private Home", privacy_class="private_residential", discoverability="restricted")
        ])
        result = service.search("Private Home", as_of_date="2026-12-19")
        self.assertEqual(result["resolution"], "no_match")

    def test_restricted_search_requires_authenticated_principal(self):
        service = ForwardGeocodingService([
            record("home-1", "Private Home", privacy_class="private_residential", discoverability="restricted")
        ])
        with self.assertRaises(ForwardGeocodingError):
            service.search("Private Home", as_of_date="2026-12-19", include_restricted=True)
        principal = Principal("test-client", frozenset({"places:private:read"}))
        result = service.search("Private Home", as_of_date="2026-12-19",
                                include_restricted=True, principal=principal)
        self.assertEqual(result["result_count"], 1)

    def test_not_discoverable_records_never_appear(self):
        service = ForwardGeocodingService([
            record("secret-1", "Hidden Place", discoverability="not_discoverable")
        ])
        result = service.search("Hidden Place", as_of_date="2026-12-19")
        self.assertEqual(result["result_count"], 0)

    def test_valid_time_filters_expired_record(self):
        service = ForwardGeocodingService([record("old-1", "Old Market", valid_to="2020-12-31")])
        result = service.search("Old Market", as_of_date="2026-12-19")
        self.assertEqual(result["result_count"], 0)

    def test_bad_coordinates_privacy_and_duplicate_refs_rejected(self):
        with self.assertRaises(ForwardGeocodingError):
            ForwardGeocodingService([record("bad", "Bad", latitude=91)])
        with self.assertRaises(ForwardGeocodingError):
            ForwardGeocodingService([record("bad", "Bad", privacy_class="unknown")])
        item = record("dup", "Duplicate")
        with self.assertRaises(ForwardGeocodingError):
            ForwardGeocodingService([item, item])

    def test_invalid_query_date_and_limit_rejected(self):
        service = ForwardGeocodingService([record("market-1", "Market")])
        with self.assertRaises(ForwardGeocodingError):
            service.search("Market", as_of_date="not-a-date")
        with self.assertRaises(ForwardGeocodingError):
            service.search("Market", as_of_date="2026-12-19", limit=0)

if __name__ == "__main__":
    unittest.main()
