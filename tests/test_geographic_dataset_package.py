import hashlib
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.verify_geographic_dataset_package import (
    PackageVerificationError, verify_package,
)


class GeographicDatasetPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, content):
        path = self.root / name
        path.write_bytes(content)
        return path

    def test_verifies_checksum_and_reports_unapproved_status(self):
        payload = b'{"type":"FeatureCollection","features":[]}'
        path = self.write("boundaries.geojson", payload)
        result = verify_package(path, hashlib.sha256(payload).hexdigest())
        self.assertTrue(result["checksum_verified"])
        self.assertFalse(result["dataset_approved"])
        self.assertFalse(result["publication_authorised"])

    def test_rejects_checksum_mismatch(self):
        path = self.write("data.geojson", b"not the expected bytes")
        with self.assertRaisesRegex(PackageVerificationError, "checksum"):
            verify_package(path, "a" * 64)

    def test_rejects_unsupported_format(self):
        path = self.write("data.shp", b"shape")
        with self.assertRaisesRegex(PackageVerificationError, "format"):
            verify_package(path, hashlib.sha256(b"shape").hexdigest())

    def test_rejects_oversized_file(self):
        path = self.write("data.json", b"12345")
        with self.assertRaisesRegex(PackageVerificationError, "limit"):
            verify_package(path, hashlib.sha256(b"12345").hexdigest(), max_bytes=4)

    def test_rejects_corrupt_zip(self):
        payload = b"not a zip"
        path = self.write("package.zip", payload)
        with self.assertRaisesRegex(PackageVerificationError, "corrupt"):
            verify_package(path, hashlib.sha256(payload).hexdigest())

    def test_rejects_zip_path_traversal(self):
        path = self.root / "unsafe.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../private.txt", "secret")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "unsafe path"):
            verify_package(path, digest)

    def test_valid_zip_is_inspected_without_extraction(self):
        path = self.root / "package.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("boundaries.geojson", '{"type":"FeatureCollection","features":[]}')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result = verify_package(path, digest)
        self.assertEqual(result["archive"]["entry_count"], 1)
        self.assertFalse(result["extraction_performed"])

    def test_rejects_windows_separator_traversal(self):
        path = self.root / "windows-unsafe.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("..\\private.txt", "secret")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "unsafe path"):
            verify_package(path, digest)

    def test_rejects_case_colliding_duplicate_paths(self):
        path = self.root / "duplicate.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Areas/County.geojson", "{}")
            archive.writestr("areas/county.geojson", "{}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "duplicate"):
            verify_package(path, digest)

    def test_rejects_incomplete_shapefile_companion_set(self):
        path = self.root / "incomplete-shapefile.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("county.shp", b"shape")
            archive.writestr("county.dbf", b"attributes")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "missing a required"):
            verify_package(path, digest)

    def test_accepts_complete_shapefile_companion_names_without_extracting(self):
        path = self.root / "complete-shapefile.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("county/County.SHP", b"shape")
            archive.writestr("county/county.shx", b"index")
            archive.writestr("county/COUNTY.dbf", b"attributes")
            archive.writestr("county/County.prj", b"projection")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result = verify_package(path, digest)
        self.assertEqual(result["archive"]["shapefile_dataset_count"], 1)
        self.assertFalse(result["extraction_performed"])

    def test_rejects_extreme_zip_compression_ratio(self):
        path = self.root / "zip-bomb.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("repeated.txt", b"0" * (1024 * 1024))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "compression ratio"):
            verify_package(path, digest)

    def test_rejects_zip_symbolic_link(self):
        import stat
        path = self.root / "symlink.zip"
        info = zipfile.ZipInfo("linked.geojson")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(info, "target.geojson")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "symbolic link"):
            verify_package(path, digest)

    def create_gpkg(self, path, application_id=0x47504B47):
        connection = sqlite3.connect(path)
        connection.execute(f"PRAGMA application_id={application_id}")
        connection.execute("PRAGMA user_version=10300")
        connection.executescript("""
            CREATE TABLE gpkg_spatial_ref_sys (
                srs_name TEXT NOT NULL, srs_id INTEGER NOT NULL PRIMARY KEY,
                organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL,
                definition TEXT NOT NULL, description TEXT
            );
            CREATE TABLE gpkg_contents (
                table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL,
                identifier TEXT UNIQUE, description TEXT DEFAULT '',
                last_change DATETIME NOT NULL, min_x DOUBLE, min_y DOUBLE,
                max_x DOUBLE, max_y DOUBLE, srs_id INTEGER
            );
            CREATE TABLE gpkg_geometry_columns (
                table_name TEXT NOT NULL, column_name TEXT NOT NULL,
                geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL,
                z TINYINT NOT NULL, m TINYINT NOT NULL,
                PRIMARY KEY (table_name, column_name)
            );
            CREATE TABLE boundaries (fid INTEGER PRIMARY KEY, geom BLOB);
        """)
        connection.execute("INSERT INTO gpkg_spatial_ref_sys VALUES ('WGS 84',4326,'EPSG',4326,'EPSG:4326','')")
        connection.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier,last_change,srs_id) VALUES ('boundaries','features','boundaries','2026-12-19T00:00:00.000Z',4326)")
        connection.execute("INSERT INTO gpkg_geometry_columns VALUES ('boundaries','geom','GEOMETRY',4326,0,0)")
        connection.commit()
        connection.close()

    def test_inspects_geopackage_read_only_without_extracting(self):
        path = self.root / "boundaries.gpkg"
        self.create_gpkg(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result = verify_package(path, digest)
        self.assertEqual(result["geopackage"]["integrity_check"], "ok")
        self.assertEqual(result["geopackage"]["feature_tables"], ["boundaries"])
        self.assertTrue(result["geopackage"]["read_only"])
        self.assertFalse(result["extraction_performed"])
        self.assertFalse(result["dataset_approved"])

    def test_rejects_sqlite_file_that_is_not_a_geopackage(self):
        path = self.root / "not-geopackage.gpkg"
        self.create_gpkg(path, application_id=0)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(PackageVerificationError, "application_id"):
            verify_package(path, digest)

    def test_rejects_symlink_package_path(self):
        target = self.write("target.json", b"{}")
        link = self.root / "link.json"
        link.symlink_to(target)
        with self.assertRaisesRegex(PackageVerificationError, "non-symlink"):
            verify_package(link, hashlib.sha256(b"{}").hexdigest())


if __name__ == "__main__":
    unittest.main()
