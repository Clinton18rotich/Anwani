"""Validate device-reported position observations without overstating trust.

Coordinates use WGS 84 latitude/longitude. This module validates metadata; it
cannot authenticate a receiver, detect spoofing, or prove physical presence.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math


class PositionObservationError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


POSITION_SOURCES = {
    "gps", "galileo", "glonass", "beidou", "multi_gnss",
    "network_assisted", "wifi", "cellular", "manual_pin",
}
FIX_TYPES = {"unknown", "autonomous", "differential", "rtk_float", "rtk_fixed", "network"}
ALTITUDE_REFERENCES = {"ellipsoidal", "orthometric"}


def _number(value, field, minimum=None, maximum=None, required=False):
    if value is None and not required:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PositionObservationError("INVALID_" + field.upper(), f"{field} must be a finite number")
    try:
        valid = math.isfinite(value)
    except (OverflowError, TypeError):
        valid = False
    if not valid or (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise PositionObservationError("INVALID_" + field.upper(), f"{field} is outside its permitted range")
    return float(value)


def _timestamp(value, field):
    if not isinstance(value, str):
        raise PositionObservationError("INVALID_" + field.upper(), f"{field} must be timezone-aware ISO-8601")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PositionObservationError("INVALID_" + field.upper(), f"{field} must be timezone-aware ISO-8601") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise PositionObservationError("TIMEZONE_REQUIRED", f"{field} must include a timezone")
    return result.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_position_observation(payload):
    if not isinstance(payload, dict):
        raise PositionObservationError("INVALID_OBSERVATION", "position observation must be an object")
    latitude = _number(payload.get("latitude"), "latitude", -90, 90, True)
    longitude = _number(payload.get("longitude"), "longitude", -180, 180, True)
    source = payload.get("position_source")
    if not isinstance(source, str) or source not in POSITION_SOURCES:
        raise PositionObservationError("INVALID_POSITION_SOURCE", "position_source is unsupported")
    observed_at = _timestamp(payload.get("observed_at"), "observed_at")
    accuracy = _number(payload.get("horizontal_accuracy_m"), "horizontal_accuracy_m", 0, 100000, True)
    vertical_accuracy = _number(payload.get("vertical_accuracy_m"), "vertical_accuracy_m", 0, 100000)
    altitude = _number(payload.get("altitude_m"), "altitude_m", -12000, 100000)
    speed = _number(payload.get("speed_mps"), "speed_mps", 0, 1500)
    bearing = _number(payload.get("bearing_deg"), "bearing_deg", 0, 360)
    satellites = payload.get("satellites_used")
    if satellites is not None and (isinstance(satellites, bool) or not isinstance(satellites, int) or not 0 <= satellites <= 256):
        raise PositionObservationError("INVALID_SATELLITES_USED", "satellites_used must be an integer from 0 to 256")
    fix_type = payload.get("fix_type", "unknown")
    if not isinstance(fix_type, str) or fix_type not in FIX_TYPES:
        raise PositionObservationError("INVALID_FIX_TYPE", "fix_type is unsupported")
    altitude_reference = payload.get("altitude_reference")
    if altitude is None and (altitude_reference is not None or vertical_accuracy is not None):
        raise PositionObservationError("ALTITUDE_METADATA_WITHOUT_ALTITUDE", "altitude metadata requires altitude_m")
    if altitude is not None and altitude_reference not in ALTITUDE_REFERENCES:
        raise PositionObservationError("ALTITUDE_REFERENCE_REQUIRED", "altitude_reference must be ellipsoidal or orthometric")
    if source in {"network_assisted", "wifi", "cellular", "manual_pin"} and (fix_type in {"differential", "rtk_float", "rtk_fixed"} or satellites is not None):
        raise PositionObservationError("INCONSISTENT_POSITION_METADATA", "GNSS fix and satellite metadata cannot be asserted for this source")
    return {
        "latitude": latitude,
        "longitude": longitude,
        "coordinate_reference_system": "EPSG:4326",
        "coordinate_order": "latitude_longitude",
        "position_source": source,
        "observed_at": observed_at,
        "horizontal_accuracy_m": accuracy,
        "altitude_m": altitude,
        "altitude_reference": altitude_reference,
        "vertical_accuracy_m": vertical_accuracy,
        "speed_mps": speed,
        "bearing_deg": bearing,
        "fix_type": fix_type,
        "satellites_used": satellites,
        "trust_status": "device_or_client_reported_unverified",
        "spoofing_assessment": "not_performed",
        "proves_physical_presence": False,
    }
