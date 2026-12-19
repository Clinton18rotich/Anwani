# Geographic Dataset Package Verification

**Status:** Byte-level intake utility implemented; no package has been accepted or published.

`scripts/verify_geographic_dataset_package.py` verifies the checksum supplied by a source manifest against the actual received file. It streams SHA-256 computation, enforces a hard byte limit, rejects unsupported formats and inspects ZIP entry paths (including Windows separators and drive paths), duplicate/case-colliding names, symlinks and special files, encrypted/unsupported members, entry counts, declared and observed expanded bytes, CRC/read integrity and compression ratios without extracting archive contents.

Supported package suffixes are GeoJSON, JSON, ZIP and GeoPackage. This is a container/byte verification stage only. ZIP members are streamed through the decompressor to verify their actual byte count and CRC, but are never written to disk. Only stored and deflated members are accepted. GeoJSON content validation and GeoPackage/ShapeFile format parsing remain separate steps.

A successful result means only that the bytes match the expected digest and pass these preliminary package checks. It does not prove:
- source authenticity or legal authority;
- licence or redistribution permission;
- absence of personal data;
- correct CRS, geometry or topology;
- completeness or national coverage;
- suitability for public API publication.

The next stages remain source review, privacy/licence review, format parsing, geometry validation, classification review and an explicit governed dataset release. No files are extracted, no storage is provisioned, and no dataset is approved by this utility.
