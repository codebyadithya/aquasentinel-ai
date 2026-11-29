from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
import math
from typing import Any

import numpy as np
from shapely.geometry import box, shape
from shapely.ops import transform as transform_geometry

from worker.indicators import INDICATORS, indicator_statistics, scl_valid_mask, spectral_index, surface_reflectance


def parse_l2a_radiometry(metadata_path: Path) -> dict[str, Any]:
    """Read quantification and per-band BOA offsets from an L2A product XML."""
    try:
        root = ET.parse(metadata_path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise ValueError("Could not parse Sentinel-2 product metadata XML") from exc
    quantification = root.find(".//{*}BOA_QUANTIFICATION_VALUE")
    if quantification is None or quantification.text is None:
        raise ValueError("Sentinel-2 L2A XML has no BOA quantification value")
    try:
        quant_value = float(quantification.text)
    except ValueError as exc:
        raise ValueError("Invalid BOA quantification value") from exc
    if not np.isfinite(quant_value) or quant_value <= 0:
        raise ValueError("Invalid BOA quantification value")
    offsets: dict[int, float] = {}
    for node in root.findall(".//{*}BOA_ADD_OFFSET"):
        band_id = node.attrib.get("band_id")
        if band_id is None or node.text is None:
            continue
        try:
            offsets[int(band_id)] = float(node.text)
        except ValueError as exc:
            raise ValueError("Invalid per-band BOA offset") from exc
    baseline = root.findtext(".//{*}PROCESSING_BASELINE")
    return {"quantification_value": quant_value, "offsets_by_band_id": offsets, "processing_baseline": baseline}


def create_indices(
    reflectance_bands: dict[str, np.ndarray],
    scl: np.ndarray,
    *,
    include: tuple[str, ...] = ("ndwi", "mndwi", "ndvi"),
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Calculate continuous indices on a caller-aligned explicit target grid."""
    quality = scl_valid_mask(scl)
    if next(iter(reflectance_bands.values())).shape != quality.shape:
        raise ValueError("SCL must use nearest-neighbour alignment to the analysis grid")
    output: dict[str, np.ndarray] = {}
    for indicator_id in include:
        definition = INDICATORS.get(indicator_id)
        if definition is None:
            raise ValueError(f"Unsupported output: {indicator_id}")
        output[indicator_id] = spectral_index(indicator_id, reflectance_bands, quality)
    pixel_count = int(quality.size)
    valid_count = int(np.count_nonzero(quality & np.isfinite(next(iter(reflectance_bands.values())))))
    report = {
        "mask_method": "SCL classes 4, 5 and 6 retained; 0-3 and 7-11 excluded",
        "valid_pixel_count": valid_count,
        "masked_pixel_count": pixel_count - valid_count,
        "valid_pixel_percent": (valid_count / pixel_count * 100) if pixel_count else 0.0,
        "indices": {key: indicator_statistics(value) for key, value in output.items()},
        "formulas": {key: INDICATORS[key].formula for key in output},
    }
    return output, report


def write_cog(array: np.ndarray, reference_profile: dict[str, Any], output_path: Path, *, nodata: float = -9999.0) -> dict[str, Any]:
    """Write and structurally validate a COG using Rasterio/GDAL when installed."""
    try:
        import rasterio
    except ImportError as exc:
        raise RuntimeError("Rasterio is required to publish COG outputs") from exc
    values = np.asarray(array, dtype=np.float32)
    if values.ndim != 2:
        raise ValueError("COG output must be a single 2D band")
    values = np.where(np.isfinite(values), values, nodata).astype(np.float32, copy=False)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    profile = dict(reference_profile)
    profile.update(driver="GTiff", count=1, dtype="float32", nodata=nodata, compress="DEFLATE", tiled=True, blockxsize=512, blockysize=512)
    with rasterio.open(output_path, "w", **profile) as destination:
        destination.write(values, 1)
        destination.set_band_description(1, "continuous spectral index")
        destination.update_tags(AREA_OR_POINT="Area")
    temporary = output_path.with_name(output_path.stem + ".cog.tif")
    output_path.replace(temporary)
    try:
        from rasterio.shutil import copy as copy_raster

        copy_raster(temporary, output_path, driver="COG", compress="DEFLATE", blocksize=512)
    finally:
        temporary.unlink(missing_ok=True)
    with rasterio.open(output_path) as check:
        if check.width != values.shape[1] or check.height != values.shape[0] or check.count != 1:
            raise RuntimeError("Generated COG dimensions failed validation")
        layout = check.tags(ns="IMAGE_STRUCTURE").get("LAYOUT")
        if layout != "COG":
            raise RuntimeError("GDAL did not identify the output as a Cloud Optimized GeoTIFF")
        return {
            "width": check.width,
            "height": check.height,
            "crs": check.crs.to_string() if check.crs else None,
            "transform": tuple(check.transform),
            "resolution": check.res,
            "nodata": check.nodata,
            "layout": layout,
        }


def process_safe_product(safe_root: Path, aoi_geojson: dict[str, Any], outputs: list[str], output_directory: Path) -> list[dict[str, Any]]:
    """Process requested S2 L2A continuous indices from a downloaded SAFE tree.

    Grid construction uses the AOI centroid's UTM zone. S2 native 20 m SWIR
    remains 20 m for MNDWI; nearest-neighbour is used only for the SCL mask.
    """
    try:
        import rasterio
        from affine import Affine
        from rasterio.enums import Resampling
        from rasterio.features import geometry_mask
        from rasterio.vrt import WarpedVRT
        from rasterio.warp import transform_bounds
    except ImportError as exc:
        raise RuntimeError("Rasterio is required for Sentinel-2 SAFE processing") from exc

    requested = list(dict.fromkeys(outputs))
    if not requested or any(output not in INDICATORS for output in requested):
        raise ValueError("Sentinel-2 outputs must be selected from NDWI, MNDWI and NDVI")
    metadata_files = list(safe_root.rglob("MTD_MSIL2A.xml"))
    if len(metadata_files) != 1:
        raise ValueError("SAFE archive must contain exactly one Sentinel-2 L2A product metadata file")
    radio = parse_l2a_radiometry(metadata_files[0])
    geometry = shape(aoi_geojson)
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Saved job AOI is empty or invalid")
    longitude, latitude = geometry.representative_point().coords[0]
    zone = max(1, min(60, int((longitude + 180) // 6) + 1))
    epsg = (32600 if latitude >= 0 else 32700) + zone
    from pyproj import Transformer

    project = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform
    projected_aoi = transform_geometry(project, geometry)
    if not projected_aoi.is_valid:
        raise ValueError("AOI could not be projected to a valid metric analysis grid")
    band_id = {"B01": 0, "B02": 1, "B03": 2, "B04": 3, "B05": 4, "B06": 5, "B07": 6, "B08": 7, "B8A": 8, "B09": 9, "B10": 10, "B11": 11, "B12": 12}
    outputs_records = []
    for indicator_id in requested:
        resolution = 20 if indicator_id == "mndwi" else 10
        definition = INDICATORS[indicator_id]
        needed = set(definition.input_bands)
        if resolution == 10:
            needed.add("SCL")
        else:
            needed.add("SCL")
        bounds = projected_aoi.bounds
        left = math.floor(bounds[0] / resolution) * resolution
        bottom = math.floor(bounds[1] / resolution) * resolution
        right = math.ceil(bounds[2] / resolution) * resolution
        top = math.ceil(bounds[3] / resolution) * resolution
        width, height = int((right - left) / resolution), int((top - bottom) / resolution)
        pixel_count = width * height
        if width <= 0 or height <= 0 or pixel_count > 100_000_000:
            raise ValueError("AOI output grid is empty or exceeds the 100-million-pixel job safety limit")
        transform = Affine(resolution, 0, left, 0, -resolution, top)
        output_shape = (height, width)

        def locate_band(name: str) -> Path:
            matches = [path for path in safe_root.rglob("*.jp2") if path.name.endswith(f"_{name}_{'20' if name in {'B11','B12','SCL'} else '10'}m.jp2")]
            if len(matches) != 1:
                raise ValueError(f"Expected one SAFE asset for {name}; found {len(matches)}")
            return matches[0]

        arrays: dict[str, np.ndarray] = {}
        for name in needed:
            path = locate_band(name)
            resampling = Resampling.nearest if name == "SCL" else Resampling.bilinear
            with rasterio.open(path) as source:
                vrt_options = {
                    "crs": f"EPSG:{epsg}",
                    "transform": transform,
                    "width": width,
                    "height": height,
                    "resampling": resampling,
                    "nodata": source.nodata,
                }
                with WarpedVRT(source, **vrt_options) as vrt:
                    values = vrt.read(1, masked=True)
            if name == "SCL":
                arrays[name] = np.asarray(values.filled(0))
            else:
                band_array = values.astype(np.float32).filled(np.nan)
                arrays[name] = surface_reflectance(
                    band_array,
                    radio["quantification_value"],
                    radio["offsets_by_band_id"].get(band_id[name], 0.0),
                    nodata=0,
                )
        inside_aoi = geometry_mask([projected_aoi.__geo_interface__], output_shape=output_shape, transform=transform, invert=True)
        valid_mask = scl_valid_mask(arrays["SCL"]) & inside_aoi
        reflectance_bands = {name: array for name, array in arrays.items() if name != "SCL"}
        result = spectral_index(indicator_id, reflectance_bands, valid_mask)
        profile = {
            "driver": "GTiff",
            "height": height,
            "width": width,
            "count": 1,
            "dtype": "float32",
            "crs": f"EPSG:{epsg}",
            "transform": transform,
            "nodata": -9999.0,
        }
        output_path = output_directory / f"{indicator_id}.tif"
        cog = write_cog(result, profile, output_path)
        report = indicator_statistics(result)
        report.update(
            {
                "native_input_resolutions_m": {band: (20 if band in {"B11", "B12"} else 10) for band in definition.input_bands},
                "output_resolution_m": resolution,
                "crs_epsg": epsg,
                "quantification_value": radio["quantification_value"],
                "boa_offsets": {band: radio["offsets_by_band_id"].get(band_id[band], 0.0) for band in definition.input_bands},
                "processing_baseline": radio["processing_baseline"],
                "mask_method": "SCL classes 4, 5 and 6; remaining SCL classes and pixels outside job AOI masked",
                "limitations": definition.limitations,
            }
        )
        projected_bounds = (left, bottom, right, top)
        wgs84_bounds = transform_bounds(f"EPSG:{epsg}", "EPSG:4326", *projected_bounds, densify_pts=21)
        footprint = transform_geometry(
            Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform,
            box(*projected_bounds),
        )
        outputs_records.append({"indicator_id": indicator_id, "path": output_path, "profile": profile, "cog": cog, "statistics": report, "bounds": projected_bounds, "bbox_wgs84": list(wgs84_bounds), "footprint": footprint.__geo_interface__, "crs_epsg": epsg, "resolution": (resolution, resolution), "quality_metadata": {"valid_pixel_count": report["valid_pixel_count"], "valid_pixel_percent": report["valid_pixel_percent"], "scene_cloud_cover_percent": None, "mask_method": report["mask_method"], "scl_available": True}, "software": {"engine": "AquaSentinel S2 L2A processor", "rasterio": rasterio.__version__}, "parameters": {"formula": definition.formula, "input_bands": list(definition.input_bands), "native_input_resolutions_m": report["native_input_resolutions_m"], "output_resolution_m": resolution, "resampling": "bilinear reflectance alignment; nearest-neighbour SCL", "processing_baseline": radio["processing_baseline"], "quantification_value": radio["quantification_value"], "boa_offsets": report["boa_offsets"]}, "band_metadata": [{"name": indicator_id, "units": "dimensionless", "description": definition.name}]})
    return outputs_records
