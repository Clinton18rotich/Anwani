"""Safely quarantine a received geographic dataset package.

This worker computes the digest from the bytes actually received. It does not
approve source authority, licence, privacy, geometry quality or publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from datetime import datetime, timezone

from scripts.validate_geographic_dataset_releases import (
    ReleaseManifestError, validate_release,
)
from scripts.inspect_geographic_package import GeoJSONInspectionError, inspect_geojson

MAX_PACKAGE_BYTES = 2 * 1024 * 1024 * 1024
ALLOWED_MEDIA_TYPES = {
    "application/geo+json",
    "application/json",
    "application/zip",
    "application/geopackage+sqlite3",
    "application/x-esri-shape",
}
CHUNK_SIZE = 1024 * 1024


class PackageIntakeError(ValueError):
    """Package cannot safely enter private quarantine."""


def _private_directory(path: Path) -> Path:
    path = path.expanduser().absolute()
    cursor = Path(path.anchor)
    for part in path.parts[1:]:
        cursor = cursor / part
        try:
            component = cursor.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(component.st_mode):
            raise PackageIntakeError("storage root path must not contain symbolic links")
        if cursor != path and not stat.S_ISDIR(component.st_mode):
            raise PackageIntakeError("storage root ancestors must be directories")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    resolved = path.resolve(strict=True)
    if resolved != path or not resolved.is_dir():
        raise PackageIntakeError("storage root must resolve to its own real directory")
    os.chmod(resolved, 0o700)
    return resolved


def intake_package(package_path, storage_root, metadata, *, known_sources, max_bytes=MAX_PACKAGE_BYTES):
    """Copy one package into private quarantine and return its verified manifest.

    metadata must contain the provenance and review fields required by the
    release validator. Hash, size, receive time and storage reference are
    always computed here, never accepted from the caller.
    """
    if not isinstance(metadata, dict):
        raise PackageIntakeError("metadata must be an object")
    forbidden = {"sha256", "byte_size", "storage_ref", "received_at"} & metadata.keys()
    if metadata.get("media_type") in {"application/geo+json", "application/json"}:
        forbidden |= {"feature_count"} & metadata.keys()
    if forbidden:
        raise PackageIntakeError("computed fields cannot be supplied: " + ", ".join(sorted(forbidden)))
    release_id = metadata.get("release_id")
    if not isinstance(release_id, str) or not re.fullmatch(r"ANW-REL-[A-Z0-9-]{4,64}", release_id):
        raise PackageIntakeError("invalid release_id")
    media_type = metadata.get("media_type")
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise PackageIntakeError("media_type is not supported for quarantine")
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes <= 0:
        raise PackageIntakeError("max_bytes must be a positive integer")

    source = Path(package_path).expanduser().absolute()
    try:
        source_stat = source.lstat()
    except OSError as exc:
        raise PackageIntakeError("package cannot be accessed") from exc
    if stat.S_ISLNK(source_stat.st_mode) or not stat.S_ISREG(source_stat.st_mode):
        raise PackageIntakeError("package must be a regular non-symlink file")
    if source_stat.st_size > max_bytes:
        raise PackageIntakeError("package exceeds configured size limit")

    root = _private_directory(Path(storage_root))
    target = root / (release_id + ".package")
    lock = root / (release_id + ".lock")
    try:
        lock_fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise PackageIntakeError("release ID is already being processed or exists") from exc

    temp_path = None
    published = False
    manifest_published = False
    manifest_path = root / (release_id + ".manifest.json")
    try:
        os.close(lock_fd)
        if target.exists() or target.is_symlink():
            raise PackageIntakeError("release ID already has a stored package")
        digest = hashlib.sha256()
        byte_size = 0
        fd, temp_name = tempfile.mkstemp(prefix=release_id + ".", suffix=".part", dir=root)
        temp_path = Path(temp_name)
        os.fchmod(fd, 0o600)
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            input_fd = os.open(source, flags)
            try:
                current = os.fstat(input_fd)
                if not stat.S_ISREG(current.st_mode):
                    raise PackageIntakeError("package must be a regular file")
                if (current.st_dev, current.st_ino) != (source_stat.st_dev, source_stat.st_ino):
                    raise PackageIntakeError("package changed while intake was starting")
                with os.fdopen(input_fd, "rb", closefd=True) as incoming, os.fdopen(fd, "wb", closefd=True) as outgoing:
                    while True:
                        chunk = incoming.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        byte_size += len(chunk)
                        if byte_size > max_bytes:
                            raise PackageIntakeError("package exceeds configured size limit")
                        digest.update(chunk)
                        outgoing.write(chunk)
                    outgoing.flush()
                    os.fsync(outgoing.fileno())
            except Exception:
                try:
                    os.close(fd)
                except OSError:
                    pass
                raise
            if byte_size == 0:
                raise PackageIntakeError("empty packages are not accepted")
            os.replace(temp_path, target)
            published = True
            temp_path = None
            os.chmod(target, 0o600)
            directory_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

        inspected = {}
        if media_type in {"application/geo+json", "application/json"}:
            inspected = inspect_geojson(target)
        manifest = dict(metadata)
        manifest.update(inspected)
        manifest.update({
            "sha256": digest.hexdigest(),
            "byte_size": byte_size,
            "received_at": datetime.now(timezone.utc).isoformat(),
            "storage_ref": "private://" + release_id + ".package",
            "release_state": "quarantined",
            "national_coverage_claimed": False,
        })
        validated = validate_release(manifest, set(known_sources))
        if manifest_path.exists() or manifest_path.is_symlink():
            raise PackageIntakeError("release manifest already exists")
        manifest_fd, manifest_temp_name = tempfile.mkstemp(
            prefix=release_id + ".", suffix=".manifest.part", dir=root
        )
        manifest_temp = Path(manifest_temp_name)
        try:
            os.fchmod(manifest_fd, 0o600)
            with os.fdopen(manifest_fd, "w", encoding="utf-8") as output:
                json.dump(validated, output, indent=2, sort_keys=True)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(manifest_temp, manifest_path)
            manifest_published = True
        finally:
            manifest_temp.unlink(missing_ok=True)
        directory_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return validated
    except Exception:
        if manifest_published and manifest_path.exists():
            manifest_path.unlink()
        if published and target.exists():
            target.unlink()
        raise
    finally:
        lock.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="local package file to quarantine")
    parser.add_argument("--metadata", required=True, help="JSON file with source/licence/privacy provenance")
    parser.add_argument("--storage-root", required=True, help="private storage directory outside the public web root")
    parser.add_argument("--max-bytes", type=int, default=MAX_PACKAGE_BYTES)
    args = parser.parse_args()
    try:
        metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
        root = Path(__file__).resolve().parents[1]
        source_registry = json.loads((root / "data/metadata/sources.json").read_text(encoding="utf-8"))
        known_sources = {entry["source_id"] for entry in source_registry["sources"]}
        manifest = intake_package(args.package, args.storage_root, metadata, known_sources=known_sources, max_bytes=args.max_bytes)
    except (OSError, json.JSONDecodeError, PackageIntakeError, ReleaseManifestError, GeoJSONInspectionError) as exc:
        parser.error(str(exc))
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
