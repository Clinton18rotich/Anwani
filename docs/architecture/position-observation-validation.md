# Position Observation Validation

**Status:** Implemented dependency-free domain validator; not yet wired to the registration API or database.

`scripts/position_observation.py` validates a client-reported location observation and preserves its source and measurement metadata. Supported sources include GPS, Galileo, GLONASS, BeiDou, multi-GNSS, network-assisted, Wi-Fi, cellular and a manually placed pin.

The validator supports WGS 84 latitude/longitude, timezone-aware observation time, horizontal accuracy, optional altitude with an explicit ellipsoidal/orthometric reference, vertical accuracy, speed, bearing, fix type and reported satellite count.

## Trust boundary

- All observations remain `device_or_client_reported_unverified`.
- The validator does not authenticate the receiver, detect spoofing or prove physical presence.
- Missing accuracy or altitude metadata is not invented.
- Altitude is rejected unless its vertical reference is explicit.
- GNSS fix/satellite metadata cannot be asserted for network, Wi-Fi, cellular or manual-pin sources.
- Coordinate range validity does not prove that a point is in Kenya or at a real building/entrance.

The module is a reusable validation layer. Existing provisional-address payloads remain backward compatible; integration and persistence require a separately reviewed migration/API change.

Tests: `tests/test_position_observation.py`.
