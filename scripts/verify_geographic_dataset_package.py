"""Verify bytes of a received geographic dataset package without extracting it."""
from __future__ import annotations
import argparse
import hashlib
import mimetypes
from pathlib import Path
import stat
import zipfile

MAX_PACKAGE_BYTES = 250 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 100_000
MAX_EXPANDED_BYTES = 2 * 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200
ALLOWED_SUFFIXES = {".geojson", ".json", ".zip", ".gpkg"}


class PackageVerificationError(ValueError):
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
    if candidate.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(candidate) as archive:
                entries = archive.infolist()
                if len(entries) > MAX_ARCHIVE_ENTRIES:
                    raise PackageVerificationError("archive contains too many entries")
                expanded = 0
                for entry in entries:
                    name = entry.filename.replace("\\\\", "/")
                    parts = name.split("/")
                    mode = entry.external_attr >> 16
                    if name.startswith("/") or any(part in {"", ".", ".."} for part in parts if part != ""):
                        raise PackageVerificationError("archive contains an unsafe path")
                    if stat.S_ISLNK(mode):
                        raise PackageVerificationError("archive contains a symbolic link")
                    expanded += entry.file_size
                    if expanded > MAX_EXPANDED_BYTES:
                        raise PackageVerificationError("archive expanded size exceeds limit")
                    if entry.file_size and entry.compress_size == 0:
                        raise PackageVerificationError("archive contains suspicious compression metadata")
                    if entry.compress_size and entry.file_size / entry.compress_size > MAX_COMPRESSION_RATIO:
                        raise PackageVerificationError("archive compression ratio exceeds limit")
                archive_summary = {"entry_count": len(entries), "declared_expanded_bytes": expanded}
        except zipfile.BadZipFile as exc:
            raise PackageVerificationError("ZIP package is corrupt") from exc

    media_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
    return {
        "filename": candidate.name,
        "sha256": actual,
        "byte_size": size,
        "media_type": media_type,
        "checksum_verified": True,
        "archive": archive_summary,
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
