"""Numerical environmental-indicator functions; inputs are arrays, never fake scenes."""
from __future__ import annotations

from typing import Any

import numpy as np
from app.services.indicator_catalog import INDICATORS


def surface_reflectance(dn: Any, quantification_value: float, boa_add_offset: float = 0.0, nodata: Any | None = None) -> np.ndarray:
    """Decode Sentinel-2 L2A reflectance without assuming scale 10000/zero offset."""
    if not np.isfinite(quantification_value) or quantification_value <= 0:
        raise ValueError("Quantification value must be finite and positive")
    values = np.asarray(dn)
    valid = np.isfinite(values) & (values != 0)
    if nodata is not None:
        valid &= values != nodata
    output = np.full(values.shape, np.nan, dtype=np.float32)
    output[valid] = (values[valid].astype(np.float64) + float(boa_add_offset)) / float(quantification_value)
    return output


def scl_valid_mask(scl: Any) -> np.ndarray:
    """Keep SCL classes vegetation, bare soil, and water (4, 5, 6).

    Excludes no-data, defective/saturated, dark-area, cloud shadow, unclassified,
    medium/high cloud, cirrus, and snow/ice classes.
    """
    return np.isin(np.asarray(scl), (4, 5, 6))


def spectral_index(indicator_id: str, bands: dict[str, Any], valid_mask: Any | None = None) -> np.ndarray:
    definition = INDICATORS.get(indicator_id)
    if definition is None:
        raise ValueError(f"Unsupported spectral indicator: {indicator_id}")
    missing = set(definition.input_bands) - bands.keys()
    if missing:
        raise ValueError(f"Required input bands are unavailable: {', '.join(sorted(missing))}")
    first = np.asarray(bands[definition.input_bands[0]], dtype=np.float32)
    second = np.asarray(bands[definition.input_bands[1]], dtype=np.float32)
    if first.shape != second.shape:
        raise ValueError("Indicator input grids must be aligned before calculation")
    denominator = first + second
    valid = np.isfinite(first) & np.isfinite(second) & np.isfinite(denominator) & (denominator != 0)
    if valid_mask is not None:
        quality = np.asarray(valid_mask, dtype=bool)
        if quality.shape != first.shape:
            raise ValueError("Quality mask must be aligned to the indicator grid")
        valid &= quality
    result = np.full(first.shape, np.nan, dtype=np.float32)
    result[valid] = (first[valid] - second[valid]) / denominator[valid]
    result[~np.isfinite(result)] = np.nan
    return result


def indicator_statistics(values: Any) -> dict[str, float | int | None]:
    array = np.asarray(values, dtype=np.float32)
    valid = np.isfinite(array)
    selected = array[valid]
    return {
        "valid_pixel_count": int(selected.size),
        "minimum": float(selected.min()) if selected.size else None,
        "maximum": float(selected.max()) if selected.size else None,
        "mean": float(selected.mean(dtype=np.float64)) if selected.size else None,
        "valid_pixel_percent": float(100 * selected.size / array.size) if array.size else 0.0,
    }
