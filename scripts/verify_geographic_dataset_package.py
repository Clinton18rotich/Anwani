"""Verify bytes of a received geographic dataset package without extracting it."""
from __future__ import annotations
import argparse
import hashlib
import mimetypes
from pathlib import Path, PurePosixPath
import stat
import sqlite3
import zipfile
import zlib

MAX_PACKAGE_BYTES = 250 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 100_000
MAX_EXPANDED_BYTES = 2 * 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200
ALLOWED_SUFFIXES = {".geojson", ".json", ".zip", ".gpkg"}


class PackageVerificationError(ValueError):
    pass



def _inspect_geopackage(candidate):
    """Read-only structural inspection; never loads SQLite extensions or modifies the package."""
    uri = candidate.resolve().as_uri() + "?mode=ro&immutable=1"
    try:
        connection = sqlite3.connect(uri, uri=True)
        connection.execute("PRAGMA query_only=ON")
        connection.execute("PRAGMA trusted_schema=OFF")
        application_id = connection.execute("PRAGMA application_id").fetchone()[0]
        user_version = connection.execute("PRAGMA user_version").fetchone()[0]
        if application_id != 0x47504B47:
            raise PackageVerificationError("SQLite file does not declare the GeoPackage application_id")
        if not 10000 <= user_version <= 19999:
            raise PackageVerificationError("GeoPackage user_version is outside supported 1.x versions")
        integrity = connection.execute("PRAGMA quick_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise PackageVerificationError("GeoPackage SQLite quick_check failed")
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        required = {"gpkg_spatial_ref_sys", "gpkg_contents"}
        if not required.issubset(tables):
            raise PackageVerificationError("GeoPackage is missing required core metadata tables")
        contents_columns = {row[1] for row in connection.execute("PRAGMA table_info(gpkg_contents)")}
        srs_columns = {row[1] for row in connection.execute("PRAGMA table_info(gpkg_spatial_ref_sys)")}
        if not {"table_name", "data_type", "srs_id"}.issubset(contents_columns):
            raise PackageVerificationError("GeoPackage gpkg_contents schema is incomplete")
        if not {"srs_id", "organization", "organization_coordsys_id", "definition"}.issubset(srs_columns):
            raise PackageVerificationError("GeoPackage spatial reference schema is incomplete")
        srs_ids = {row[0] for row in connection.execute("SELECT srs_id FROM gpkg_spatial_ref_sys")}
        content_rows = connection.execute(
            "SELECT table_name, data_type, srs_id FROM gpkg_contents ORDER BY table_name"
        ).fetchall()
        if not content_rows:
            raise PackageVerificationError("GeoPackage contains no registered data tables")
        geometry_rows = []
        if "gpkg_geometry_columns" in tables:
            geometry_rows = connection.execute(
                "SELECT table_name, column_name, geometry_type_name, srs_id FROM gpkg_geometry_columns"
            ).fetchall()
        geometry_by_table = {row[0]: row for row in geometry_rows}
        feature_tables = []
        for table_name, data_type, srs_id in content_rows:
            if not isinstance(table_name, str) or table_name not in tables:
                raise PackageVerificationError("GeoPackage contents references a missing table")
            if data_type not in {"features", "tiles", "attributes", "2d-gridded-coverage"}:
                raise PackageVerificationError("GeoPackage contains an unsupported data type")
            if srs_id is not None and srs_id not in srs_ids:
                raise PackageVerificationError("GeoPackage contents references an unknown spatial reference")
            if data_type == "features":
                geometry = geometry_by_table.get(table_name)
                if geometry is None:
                    raise PackageVerificationError("GeoPackage feature table lacks geometry metadata")
                if geometry[1] not in {row[1] for row in connection.execute(f'PRAGMA table_info("{table_name.replace(chr(34), chr(34)*2)}")')}:
                    raise PackageVerificationError("GeoPackage geometry column is missing from its feature table")
                if geometry[3] not in srs_ids:
                    raise PackageVerificationError("GeoPackage geometry metadata references an unknown spatial reference")
                if srs_id is not None and geometry[3] != srs_id:
                    raise PackageVerificationError("GeoPackage content and geometry spatial references do not match")
                feature_tables.append(table_name)
        foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
        if foreign_key_errors:
            raise PackageVerificationError("GeoPackage foreign-key check failed")
        return {
            "application_id": application_id,
            "user_version": user_version,
            "content_table_count": len(content_rows),
            "feature_tables": feature_tables,
            "spatial_reference_count": len(srs_ids),
            "integrity_check": "ok",
            "read_only": True,
        }
    except PackageVerificationError:
        raise
    except (sqlite3.Error, OSError, ValueError) as exc:
        raise PackageVerificationError("GeoPackage could not be safely inspected") from exc
    finally:
        try:
            connection.close()
        except (UnboundLocalError, AttributeError):
            pass


def verify_package(path, expected_sha256, *, max_bytes=MAX_PACKAGE_BYTES):
    candidate = Path(path)
    if candidate.is_symlink() or not candidate.is_file():
        raise PackageVerificationError("package path must be a regular non-symlink file")
    if candidate.suffix.lower() not in ALLOWED_SUFFIXES:
        raise PackageVerificationError("unsupported package format")
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or not 1 <= max_bytes <= MAX_PACKAGE_BYTES:
        raise PackageVerificationError("max_bytes must be between 1 and the hard package limit")
    size = candidate.stat().st_size
    if size <= 0 or size > max_bytes:
        raise PackageVerificationError("package is empty or exceeds the configured byte limit")
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64 or any(c not in "0123456789abcdef" for c in expected_sha256):
        raise PackageVerificationError("expected_sha256 must be lowercase SHA-256")
    digest = hashlib.sha256()
    with candidate.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    actual = digest.hexdigest()
    if actual != expected_sha256:
        raise PackageVerificationError("package checksum does not match the source manifest")

    archive_summary = None
    geopackage_summary = _inspect_geopackage(candidate) if candidate.suffix.lower() == ".gpkg" else None
    if candidate.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(candidate) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_ARCHIVE_ENTRIES:
                    raise PackageVerificationError("archive contains too many entries")
                expanded = 0
                actual_expanded = 0
                seen_names = set()
                archive_file_names = set()
                for entry in entries:
                    name = entry.filename.replace("\\", "/")
                    if not name or "\\x00" in name or name.startswith("/") or name.startswith("//"):
                        raise PackageVerificationError("archive contains an unsafe path")
                    if len(name) >= 2 and name[1] == ":":
                        raise PackageVerificationError("archive contains a drive-qualified path")
                    parts = name.split("/")
                    effective_parts = parts[:-1] if entry.is_dir() and parts[-1] == "" else parts
                    if not effective_parts or any(part in {"", ".", ".."} for part in effective_parts):
                        raise PackageVerificationError("archive contains an unsafe path")
                    canonical_name = "/".join(effective_parts).casefold()
                    if canonical_name in seen_names:
                        raise PackageVerificationError("archive contains duplicate or case-colliding paths")
                    seen_names.add(canonical_name)
                    mode = entry.external_attr >> 16
                    file_type = stat.S_IFMT(mode)
                    if stat.S_ISLNK(mode) or (file_type and not (stat.S_ISREG(mode) or stat.S_ISDIR(mode))):
                        raise PackageVerificationError("archive contains a symbolic link or special file")
                    if entry.flag_bits & 0x1:
                        raise PackageVerificationError("encrypted ZIP members are not accepted")
                    if entry.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                        raise PackageVerificationError("ZIP member uses an unsupported compression method")
                    expanded += entry.file_size
                    if expanded > MAX_EXPANDED_BYTES:
                        raise PackageVerificationError("archive expanded size exceeds limit")
                    if entry.file_size and entry.compress_size == 0:
                        raise PackageVerificationError("archive contains suspicious compression metadata")
                    if entry.compress_size and entry.file_size / entry.compress_size > MAX_COMPRESSION_RATIO:
                        raise PackageVerificationError("archive compression ratio exceeds limit")
                    if entry.is_dir():
                        continue
                    archive_file_names.add(name)
                    actual_member = 0
                    with archive.open(entry, "r") as member:
                        while chunk := member.read(1024 * 1024):
                            actual_member += len(chunk)
                            actual_expanded += len(chunk)
                            if actual_member > entry.file_size or actual_expanded > MAX_EXPANDED_BYTES:
                                raise PackageVerificationError("archive actual expanded bytes exceed declared limits")
                    if actual_member != entry.file_size:
                        raise PackageVerificationError("archive member size differs from its directory metadata")
                lower_names = {name.casefold() for name in archive_file_names}
                shapefiles = {
                    PurePosixPath(name).with_suffix("").as_posix().casefold()
                    for name in archive_file_names
                    if PurePosixPath(name).suffix.casefold() == ".shp"
                }
                companion_suffixes = {".shx", ".dbf", ".prj"}
                for stem in shapefiles:
                    for suffix in companion_suffixes:
                        if (stem + suffix) not in lower_names:
                            raise PackageVerificationError("Shapefile archive is missing a required same-basename .shp/.shx/.dbf/.prj companion")
                for name in archive_file_names:
                    member_path = PurePosixPath(name)
                    if member_path.suffix.casefold() in companion_suffixes and member_path.with_suffix("").as_posix().casefold() not in shapefiles:
                        raise PackageVerificationError("archive contains an orphan Shapefile companion without its .shp file")
                archive_summary = {"entry_count": len(entries), "declared_expanded_bytes": expanded, "verified_expanded_bytes": actual_expanded, "shapefile_dataset_count": len(shapefiles), "extraction_performed": False}
        except zipfile.BadZipFile as exc:
            raise PackageVerificationError("ZIP package is corrupt") from exc
        except (OSError, RuntimeError, NotImplementedError, EOFError, zlib.error) as exc:
            raise PackageVerificationError("ZIP member could not be safely verified") from exc

    media_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
    return {
        "filename": candidate.name,
        "sha256": actual,
        "byte_size": size,
        "media_type": media_type,
        "checksum_verified": True,
        "archive": archive_summary,
        "geopackage": geopackage_summary,
        "status": "bytes_verified_pending_content_source_privacy_and_geometry_review",
        "extraction_performed": False,
        "dataset_approved": False,
        "publication_authorised": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package")
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    result = verify_package(args.package, args.sha256)
    print(result)


if __name__ == "__main__":
    main()
