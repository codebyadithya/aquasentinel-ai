from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IndicatorDefinition:
    indicator_id: str
    name: str
    description: str
    formula: str
    input_bands: tuple[str, ...]
    units: str
    valid_range: tuple[float, float] | None
    limitations: str


INDICATORS: dict[str, IndicatorDefinition] = {
    "ndwi": IndicatorDefinition("ndwi", "NDWI (McFeeters)", "Spectral surface-water context", "(B03 - B08) / (B03 + B08)", ("B03", "B08"), "dimensionless", (-1.0, 1.0), "A spectral index, not water quality or groundwater salinity."),
    "mndwi": IndicatorDefinition("mndwi", "MNDWI (Xu)", "SWIR-based surface-water context", "(B03 - B11) / (B03 + B11)", ("B03", "B11"), "dimensionless", (-1.0, 1.0), "B11 is native 20 m; output must not be described as 10 m information."),
    "ndvi": IndicatorDefinition("ndvi", "NDVI", "Vegetation context", "(B08 - B04) / (B08 + B04)", ("B08", "B04"), "dimensionless", (-1.0, 1.0), "Vegetation context; not a salinity measurement."),
}
