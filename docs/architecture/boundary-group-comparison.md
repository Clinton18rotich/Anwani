# One-to-many and many-to-one boundary comparison

This component measures possible administrative split and merger patterns. It
supports exactly one-to-many (candidate split) and many-to-one (candidate
merger); many-to-many reorganisation is deferred.

## Measurements

All geometries pass topology validation and are transformed from EPSG:4326
into an explicitly selected approved Kenya projected metre CRS. The engine
computes the union of each side and reports intersection and union areas, IoU,
coverage in both directions, uncovered previous territory, new territory
outside the previous boundary, and internal overlap within each multi-feature
side. It retains source/version references, effective-date metadata, geometry
digests, and Shapely, GEOS, pyproj and PROJ versions.

Feature count and combined coordinate count are bounded. Source record
references must be unique across both groups.

## Interpretation and safeguards

A high coverage ratio can support a split/merger hypothesis but cannot establish
legal succession. Gaps and overlaps may arise from source scale, digitisation,
different effective dates, generalisation or incomplete source coverage. The
engine does not decide predecessor/successor IDs, create crosswalk relationships,
write historical events, merge records or promote data. It records spatial
evidence only.

Source valid_from values are retained as supplied, not treated as legal
commencement proof. Documentary instruments, source authority, classification
namespace, temporal alignment, geometry accuracy and licence require review
before any historical event is proposed.
