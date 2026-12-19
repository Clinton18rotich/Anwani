# Geographic Dataset Package Verification

**Status:** Byte-level intake utility implemented; no package has been accepted or published.

`scripts/verify_geographic_dataset_package.py` verifies the checksum supplied by a source manifest against the actual received file. It streams SHA-256 computation, enforces a hard byte limit, rejects unsupported formats and inspects ZIP entry paths (including Windows separators and drive paths), duplicate/case-colliding names, symlinks and special files, encrypted/unsupported members, entry counts, declared and observed expanded bytes, CRC/read integrity and compression ratios without extracting archive contents.

Supported package suffixes are GeoJSON, JSON, ZIP and GeoPackage. ZIP members are streamed through the decompressor to verify their actual byte count and CRC, but are never written to disk. Unsafe paths, Windows traversal, duplicate/case-colliding names, links, special files, encrypted members, unsupported compression and extreme expansion are rejected. Only stored and deflated members are accepted.

GeoPackage files are opened using SQLite read-only immutable mode with trusted schema disabled. The verifier checks the GeoPackage application ID and version, core metadata tables, referenced tables and spatial reference IDs, feature geometry-column metadata, foreign keys and SQLite quick-check. It does not load SQLite extensions, modify the file, or validate the actual feature geometry values. ZIP-contained GeoPackages are not yet parsed. For ZIP archives containing Shapefiles, the verifier checks same-basename `.shp`, `.shx`, `.dbf` and `.prj` companion names and rejects missing or orphan companions; it does not parse Shapefile geometry, attributes or CRS content.

A successful result means only that the bytes match the expected digest and pass these preliminary package checks. It does not prove:
- source authenticity or legal authority;
- licence or redistribution permission;
- absence of personal data;
- correct CRS, geometry or topology;
- completeness or national coverage;
- suitability for public API publication.

The next stages remain source review, privacy/licence review, format parsing, geometry validation, classification review and an explicit governed dataset release. No files are extracted, no storage is provisioned, and no dataset is approved by this utility.
