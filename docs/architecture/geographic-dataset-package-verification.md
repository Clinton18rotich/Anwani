# Geographic Dataset Package Verification

**Status:** Byte-level intake utility implemented; no package has been accepted or published.

`scripts/verify_geographic_dataset_package.py` verifies the checksum supplied by a source manifest against the actual received file. It streams SHA-256 computation, enforces a hard byte limit, rejects unsupported formats and inspects ZIP entry paths, symlinks, entry counts, expanded size and compression ratios without extracting archive contents.

Supported package suffixes are GeoJSON, JSON, ZIP and GeoPackage. This is a container/byte verification stage only. A ZIP can still contain unsupported or malicious content not detectable by this shallow inventory; later format-specific parsers must validate every member before use.

A successful result means only that the bytes match the expected digest and pass these preliminary package checks. It does not prove:
- source authenticity or legal authority;
- licence or redistribution permission;
- absence of personal data;
- correct CRS, geometry or topology;
- completeness or national coverage;
- suitability for public API publication.

The next stages remain source review, privacy/licence review, format parsing, geometry validation, classification review and an explicit governed dataset release. No files are extracted, no storage is provisioned, and no dataset is approved by this utility.
