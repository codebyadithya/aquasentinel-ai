"""Runtime checks for optional worker processing capabilities."""

from __future__ import annotations

import importlib
from typing import Any


def raster_dependency_status() -> dict[str, Any]:
    """Check imports and GDAL drivers used by the raster workflows.

    CHIRPS needs NumPy and the GDAL GeoTIFF driver to inspect source rasters.
    Satellite processing additionally needs the COG driver to publish outputs.
    """
    missing: list[str] = []
    versions: dict[str, str | None] = {"numpy": None, "rasterio": None, "gdal": None}
    rasterio = None
    try:
        numpy = importlib.import_module("numpy")
        versions["numpy"] = str(numpy.__version__)
    except (ImportError, OSError):
        missing.append("numpy")
    try:
        rasterio = importlib.import_module("rasterio")
        versions["rasterio"] = str(rasterio.__version__)
        versions["gdal"] = str(rasterio.__gdal_version__)
    except (ImportError, OSError):
        missing.append("rasterio/GDAL")

    drivers: set[str] = set()
    driver_error = None
    if rasterio is not None:
        try:
            with rasterio.Env() as environment:
                drivers = set(environment.drivers())
        except Exception as exc:  # GDAL may import but fail to initialize its drivers.
            driver_error = type(exc).__name__

    geotiff_readable = rasterio is not None and "GTiff" in drivers
    cog_writable = rasterio is not None and "COG" in drivers
    if rasterio is not None and not geotiff_readable:
        missing.append("GDAL GTiff driver")
    return {
        "available": not missing,
        "missing": missing,
        "versions": versions,
        "geotiff_readable": geotiff_readable,
        "cog_writable": cog_writable,
        "driver_error": driver_error,
    }
