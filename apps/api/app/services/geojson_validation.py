from __future__ import annotations

import math
from typing import Any

from fastapi import HTTPException
from shapely.errors import GEOSException
from shapely.geometry import MultiPolygon, shape
from shapely import get_num_coordinates
from shapely.validation import explain_validity

MAX_GEOJSON_VERTICES = 50_000


def _polygon_rings_are_closed(coordinates: list[Any], geometry_type: str) -> bool:
    polygons = [coordinates] if geometry_type == "Polygon" else coordinates
    if not isinstance(polygons, (list, tuple)):
        return False
    for polygon in polygons:
        if not isinstance(polygon, (list, tuple)) or not polygon:
            return False
        for ring in polygon:
            if not isinstance(ring, (list, tuple)) or len(ring) < 4 or ring[0] != ring[-1]:
                return False
            if any(
                not isinstance(position, (list, tuple))
                or len(position) < 2
                or isinstance(position[0], bool)
                or isinstance(position[1], bool)
                or not isinstance(position[0], (float, int))
                or not isinstance(position[1], (float, int))
                or not math.isfinite(position[0])
                or not math.isfinite(position[1])
                for position in ring
            ):
                return False
    return True


def _validate_crs(crs: Any) -> None:
    if crs is None:
        return
    if not isinstance(crs, dict):
        raise HTTPException(status_code=422, detail="GeoJSON CRS declaration is malformed")
    properties = crs.get("properties")
    crs_name = str(properties.get("name", "")).strip().upper() if isinstance(properties, dict) else ""
    supported_crs = {
        "EPSG:4326",
        "URN:OGC:DEF:CRS:EPSG::4326",
        "OGC:CRS84",
        "CRS84",
        "URN:OGC:DEF:CRS:OGC:1.3:CRS84",
        "HTTP://WWW.OPENGIS.NET/DEF/CRS/OGC/1.3/CRS84",
    }
    if crs_name not in supported_crs:
        raise HTTPException(status_code=422, detail="GeoJSON CRS must be WGS 84 / EPSG:4326")


def validate_study_area_geojson(payload: dict[str, Any]):
    _validate_crs(payload.get("crs"))

    if payload.get("type") == "FeatureCollection":
        features = payload.get("features")
        if not isinstance(features, list) or len(features) != 1:
            raise HTTPException(status_code=422, detail="FeatureCollection must contain exactly one boundary feature")
        feature = features[0]
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise HTTPException(status_code=422, detail="Invalid GeoJSON FeatureCollection")
        geometry_json = feature.get("geometry")
    elif payload.get("type") == "Feature":
        geometry_json = payload.get("geometry")
    else:
        geometry_json = payload

    if not isinstance(geometry_json, dict) or geometry_json.get("type") not in {"Polygon", "MultiPolygon"}:
        raise HTTPException(status_code=422, detail="Study-area geometry must be a GeoJSON Polygon or MultiPolygon")
    _validate_crs(geometry_json.get("crs"))
    coordinates = geometry_json.get("coordinates")
    if not isinstance(coordinates, (list, tuple)) or not _polygon_rings_are_closed(
        coordinates, geometry_json["type"]
    ):
        raise HTTPException(status_code=422, detail="Polygon rings must contain at least four positions and be closed")

    try:
        geometry = shape(geometry_json)
    except (TypeError, ValueError, KeyError, GEOSException) as exc:
        raise HTTPException(status_code=422, detail="Invalid GeoJSON geometry structure") from exc
    if geometry.is_empty:
        raise HTTPException(status_code=422, detail="Study-area geometry cannot be empty")
    if not geometry.is_valid:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid polygon topology: {explain_validity(geometry)}. Geometry was not repaired.",
        )
    if len(geometry.bounds) != 4 or not all(map(lambda value: -180 <= value <= 180, (geometry.bounds[0], geometry.bounds[2]))):
        raise HTTPException(status_code=422, detail="Longitude values must be within [-180, 180]")
    if not all(-90 <= value <= 90 for value in (geometry.bounds[1], geometry.bounds[3])):
        raise HTTPException(status_code=422, detail="Latitude values must be within [-90, 90]")
    vertex_count = int(get_num_coordinates(geometry))
    if vertex_count > MAX_GEOJSON_VERTICES:
        raise HTTPException(status_code=413, detail=f"Boundary exceeds {MAX_GEOJSON_VERTICES} vertices")
    return MultiPolygon([geometry]) if geometry.geom_type == "Polygon" else geometry
