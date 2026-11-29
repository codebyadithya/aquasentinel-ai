from __future__ import annotations

from typing import Any

import numpy as np


def terrain_slope_degrees(elevation: Any, pixel_size_x_m: float, pixel_size_y_m: float, nodata: float | None = None) -> np.ndarray:
    """Horn-style local terrain slope, in degrees; no inference about flooding."""
    if pixel_size_x_m <= 0 or pixel_size_y_m <= 0:
        raise ValueError("Raster pixel dimensions must be positive metres")
    values = np.asarray(elevation, dtype=np.float32)
    if values.ndim != 2 or min(values.shape) < 3:
        raise ValueError("Slope requires a 2D elevation grid of at least 3x3")
    valid = np.isfinite(values)
    if nodata is not None:
        valid &= values != nodata
    safe = np.where(valid, values, np.nan)
    dzdy, dzdx = np.gradient(safe, pixel_size_y_m, pixel_size_x_m)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy))).astype(np.float32)
    slope[~np.isfinite(slope)] = np.nan
    # Finite differences require a full neighbouring support at each output pixel.
    slope[0, :] = np.nan
    slope[-1, :] = np.nan
    slope[:, 0] = np.nan
    slope[:, -1] = np.nan
    return slope


def rainfall_period_sum(daily_or_period_arrays: list[Any], nodata: float | None = None) -> tuple[np.ndarray, dict[str, Any]]:
    """Sum only valid source-grid observations; missing values remain missing."""
    if not daily_or_period_arrays:
        raise ValueError("At least one observed precipitation raster is required")
    arrays = [np.asarray(item, dtype=np.float32) for item in daily_or_period_arrays]
    shape = arrays[0].shape
    if any(array.shape != shape for array in arrays):
        raise ValueError("Rainfall inputs must share the same source grid")
    stack = np.stack(arrays)
    valid = np.isfinite(stack)
    if nodata is not None:
        valid &= stack != nodata
    count = valid.sum(axis=0)
    total = np.where(valid, stack, 0).sum(axis=0, dtype=np.float64).astype(np.float32)
    total[count == 0] = np.nan
    return total, {
        "source_period_count": len(arrays),
        "valid_observation_count_min": int(count.min()),
        "valid_observation_count_max": int(count.max()),
        "missing_values_filled": False,
        "aggregation": "sum of available source periods; source-grid pixels with no observations remain NoData",
    }


def temporal_median_composite(
    observations: list[Any], *, processing_baselines: list[str | None], pixel_size_m: list[float]
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Build a median from selected observations on a compatible grid; never interpolate dates."""
    if not observations or len(observations) != len(processing_baselines) or len(observations) != len(pixel_size_m):
        raise ValueError("Composite inputs require matching observation metadata")
    arrays = [np.asarray(item, dtype=np.float32) for item in observations]
    if any(array.ndim != 2 or array.shape != arrays[0].shape for array in arrays):
        raise ValueError("Composite observations must share one two-dimensional grid")
    if len(set(processing_baselines)) > 1 or any(abs(size - pixel_size_m[0]) > 1e-6 for size in pixel_size_m):
        raise ValueError("Composite inputs have incompatible processing baselines or resolution")
    stack = np.stack(arrays)
    valid_count = np.isfinite(stack).sum(axis=0).astype(np.uint16)
    with np.errstate(all="ignore"):
        composite = np.nanmedian(stack, axis=0).astype(np.float32)
    composite[valid_count == 0] = np.nan
    return composite, valid_count, {
        "method": "pixel-wise median of valid observations",
        "source_observation_count": len(arrays),
        "processing_baseline": processing_baselines[0],
        "output_resolution_m": pixel_size_m[0],
        "interpolated_observations": False,
        "valid_observation_count_min": int(valid_count.min()),
        "valid_observation_count_max": int(valid_count.max()),
    }


def chirps_source_description() -> dict[str, str]:
    return {
        "source": "Climate Hazards Center CHIRPS v3",
        "source_url": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/",
        "native_resolution": "0.05 degree (~5 km; latitude-dependent ground distance)",
        "cadences": "daily (disaggregated), pentad, dekad, monthly, annual",
        "date_label_caveat": "Daily values partition pentadal totals and are not uniform point-observation windows.",
    }
