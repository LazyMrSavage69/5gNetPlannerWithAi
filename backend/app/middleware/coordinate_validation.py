from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from fastapi import Request
from starlette.responses import JSONResponse

LAT_KEYS = {"lat", "latitude", "min_lat", "max_lat"}
LON_KEYS = {"lon", "lng", "longitude", "min_lon", "max_lon"}

_NUMBER_PATTERN = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"
_POINT_PATTERN = re.compile(rf"POINT\s*\(\s*({_NUMBER_PATTERN})\s+({_NUMBER_PATTERN})\s*\)", re.IGNORECASE)
_POLYGON_PATTERN = re.compile(rf"\(\s*({_NUMBER_PATTERN})\s+({_NUMBER_PATTERN})", re.IGNORECASE)


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _invalid_coordinate_response(message: str, details: dict[str, Any]) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "INVALID_COORDINATE",
                "message": message,
                "details": details,
            }
        },
    )


def _validate_wkt(wkt: str) -> tuple[bool, str | None, dict[str, Any] | None]:
    point_match = _POINT_PATTERN.search(wkt)
    if point_match:
        lon = _to_float(point_match.group(1))
        lat = _to_float(point_match.group(2))
        if lon is None or lat is None:
            return False, "Unable to parse POINT WKT coordinates", {"value": wkt}
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return False, "POINT coordinates out of bounds", {"lat": lat, "lon": lon}
        return True, None, None

    if "POLYGON" in wkt.upper():
        pairs = _POLYGON_PATTERN.findall(wkt)
        for lon_text, lat_text in pairs:
            lon = _to_float(lon_text)
            lat = _to_float(lat_text)
            if lon is None or lat is None:
                return False, "Unable to parse POLYGON coordinates", {"value": wkt}
            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                return False, "POLYGON coordinates out of bounds", {"lat": lat, "lon": lon}
    return True, None, None


def _walk_and_validate(payload: Any, path: str = "$") -> tuple[bool, str | None, dict[str, Any] | None]:
    if isinstance(payload, dict):
        lower_map = {str(k).lower(): (k, v) for k, v in payload.items()}

        for key in LAT_KEYS:
            if key in lower_map:
                raw_key, raw_value = lower_map[key]
                lat = _to_float(raw_value)
                if lat is None or not (-90.0 <= lat <= 90.0):
                    return False, f"Latitude is out of bounds at {path}.{raw_key}", {"value": raw_value}

        for key in LON_KEYS:
            if key in lower_map:
                raw_key, raw_value = lower_map[key]
                lon = _to_float(raw_value)
                if lon is None or not (-180.0 <= lon <= 180.0):
                    return False, f"Longitude is out of bounds at {path}.{raw_key}", {"value": raw_value}

        for raw_key, raw_value in payload.items():
            key_lower = str(raw_key).lower()
            if key_lower.endswith("_wkt") and isinstance(raw_value, str):
                ok, msg, details = _validate_wkt(raw_value)
                if not ok:
                    return False, msg, details
            ok, msg, details = _walk_and_validate(raw_value, f"{path}.{raw_key}")
            if not ok:
                return ok, msg, details

    if isinstance(payload, list):
        for index, item in enumerate(payload):
            ok, msg, details = _walk_and_validate(item, f"{path}[{index}]")
            if not ok:
                return ok, msg, details

    return True, None, None


async def coordinate_validation_middleware(request: Request, call_next: Callable[[Request], Any]) -> Any:
    if request.method in {"POST", "PUT", "PATCH"} and request.headers.get("content-type", "").startswith("application/json"):
        body = await request.body()
        if body:
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = None

            if payload is not None:
                is_valid, message, details = _walk_and_validate(payload)
                if not is_valid:
                    return _invalid_coordinate_response(message or "Invalid coordinates", details or {})

            async def receive() -> dict[str, Any]:
                return {"type": "http.request", "body": body, "more_body": False}

            request._receive = receive  # type: ignore[attr-defined]

    return await call_next(request)
