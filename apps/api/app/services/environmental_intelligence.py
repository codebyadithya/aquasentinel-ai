"""Deterministic, evidence-aware environmental decision support."""
from __future__ import annotations

from typing import Any

GALDIT_WEIGHTS = {"G": 1, "A": 3, "L": 4, "D": 4, "I": 1, "T": 2}
GALDIT_FACTORS = {
    "G": "Documented aquifer occurrence/type",
    "A": "Measured/documented hydraulic conductivity",
    "L": "Groundwater head relative to a known vertical datum",
    "D": "Distance to a sourced and verified shoreline",
    "I": "Quality-controlled groundwater chemistry evidence",
    "T": "Documented aquifer thickness",
}


class NotAssessable(ValueError):
    def __init__(self, missing: list[str]):
        self.missing = missing
        super().__init__("Required GALDIT evidence is missing: " + ", ".join(missing))


def galdit_index(ratings: dict[str, float | None], weights: dict[str, float] | None = None) -> float:
    """Calculate only a complete six-factor index; never renormalize omissions."""
    chosen = weights or GALDIT_WEIGHTS
    missing = [name for name in GALDIT_FACTORS if ratings.get(name) is None]
    if missing:
        raise NotAssessable(missing)
    if set(chosen) != set(GALDIT_FACTORS) or any(value <= 0 for value in chosen.values()):
        raise ValueError("GALDIT weights must define all six factors with positive values")
    if any(not 1 <= float(ratings[key]) <= 10 for key in GALDIT_FACTORS):
        raise ValueError("Each GALDIT rating must be between 1 and 10")
    return sum(chosen[k] * float(ratings[k]) for k in GALDIT_FACTORS) / sum(chosen.values())


def readiness_report(*, study_area: dict[str, Any], sites: dict[str, int], samples: int,
                     chemistry: int, groundwater_levels: int, assets: dict[str, int],
                     environmental: dict[str, int], processing_dependencies: dict[str, bool]) -> dict[str, Any]:
    items = [
        {"id": "study_area", "label": "Study-area boundary", "status": "available_and_validated" if study_area.get("verified") else "available_provisional" if study_area.get("exists") else "missing", "detail": study_area.get("detail", "No configured boundary; no geography is assumed.")},
        {"id": "verified_groundwater_sites", "label": "Verified groundwater sampling sites", "status": "available_and_validated" if sites.get("verified_groundwater", 0) else "missing", "count": sites.get("verified_groundwater", 0), "detail": "Only verified groundwater well, observation-well, or piezometer coordinates count."},
        {"id": "groundwater_chemistry", "label": "Groundwater chemistry", "status": "available_provisional" if chemistry else "missing", "count": chemistry, "detail": "Repeated accepted groundwater chloride samples are a minimum readiness signal; analytical methods, spatial/temporal representativeness and compatible units still require review."},
        {"id": "groundwater_levels", "label": "Groundwater head", "status": "available_provisional" if groundwater_levels else "missing", "count": groundwater_levels, "detail": "Accepted values require a measuring-point elevation and documented vertical datum; datum realization/epoch and regional coverage still require review."},
        {"id": "field_samples", "label": "Field samples", "status": "available_provisional" if samples else "missing", "count": samples, "detail": "Field sample presence is not proof of quality acceptance or regional representativeness. Demo voltage is excluded from chemistry."},
        {"id": "processed_satellite", "label": "Processed satellite assets", "status": "available_provisional" if assets.get("satellite", 0) else "missing", "count": assets.get("satellite", 0), "detail": "Surface context only; optical/SAR assets do not substitute for aquifer factors."},
        {"id": "environmental_reference", "label": "Environmental reference datasets", "status": "available_provisional" if environmental.get("count", 0) else "missing", "count": environmental.get("count", 0), "detail": "Each source requires documented provenance, resolution, CRS and quality."},
    ]
    items.extend({"id": f"dependency_{name}", "label": f"Optional processing dependency: {name}", "status": "available_and_validated" if available else "blocked_dependency", "detail": "Installed in the current API environment." if available else "Not installed/detected; dependent processing remains unavailable."} for name, available in sorted(processing_dependencies.items()))
    factor_status = {
        "G": bool(sites.get("aquifer_type", 0)), "A": bool(sites.get("hydraulic_conductivity", 0)),
        "L": bool(groundwater_levels), "D": bool(study_area.get("verified_shoreline")),
        "I": chemistry >= 2, "T": bool(sites.get("aquifer_thickness", 0)),
    }
    missing_factors = [f"{code}: {GALDIT_FACTORS[code]}" for code, available in factor_status.items() if not available]
    return {"items": items, "galdit": {"status": "not_assessable" if missing_factors else "eligible_for_review", "missing_factors": missing_factors, "factor_availability": factor_status, "note": "No local rating profile is approved. Eligibility is not a confidence estimate or scientific validation."}, "known_limitations": ["No operational study-area boundary is currently configured.", "No groundwater laboratory dataset or calibrated conductivity records are available.", "No regional aquifer parameters or verified shoreline source are available.", "No raster/processed satellite outputs are currently confirmed."], "confidence": None}


def unit_conversion(value: float, source_unit: str, target_unit: str) -> float:
    """Convert only explicitly supported concentration/equivalent units."""
    supported = {("mg/L", "mg/L"): 1.0, ("µg/L", "mg/L"): 0.001, ("g/L", "mg/L"): 1000.0,
                 ("meq/L", "meq/L"): 1.0, ("mmol/L", "mmol/L"): 1.0}
    try:
        return float(value) * supported[(source_unit, target_unit)]
    except KeyError as exc:
        raise ValueError(f"Unsupported or incompatible unit conversion: {source_unit} to {target_unit}") from exc


def charge_balance_error(cations_meq_l: float, anions_meq_l: float) -> float:
    total = cations_meq_l + anions_meq_l
    if total <= 0:
        raise ValueError("Charge-balance sum must be positive")
    return 100 * (cations_meq_l - anions_meq_l) / total


def mg_l_to_meq_l(value_mg_l: float, equivalent_weight_g_per_equivalent: float) -> float:
    if value_mg_l < 0 or equivalent_weight_g_per_equivalent <= 0:
        raise ValueError("Concentration must be nonnegative and equivalent weight positive")
    return value_mg_l / equivalent_weight_g_per_equivalent


def water_level_elevation(measuring_point_elevation_m: float | None, depth_to_water_m: float | None, vertical_datum: str | None) -> float | None:
    if measuring_point_elevation_m is None or depth_to_water_m is None or not vertical_datum or not vertical_datum.strip():
        return None
    if depth_to_water_m < 0:
        raise ValueError("Depth to water cannot be negative")
    return measuring_point_elevation_m - depth_to_water_m


def fit_linear_calibration(points: list[tuple[float, float]]) -> dict[str, Any]:
    if len(points) < 2 or len({x for x, _ in points}) < 2:
        raise ValueError("At least two distinct voltage points are required")
    xbar = sum(x for x, _ in points) / len(points)
    ybar = sum(y for _, y in points) / len(points)
    denominator = sum((x - xbar) ** 2 for x, _ in points)
    slope = sum((x - xbar) * (y - ybar) for x, y in points) / denominator
    intercept = ybar - slope * xbar
    residuals = [y - (slope * x + intercept) for x, y in points]
    return {"slope": slope, "intercept": intercept, "residuals": residuals, "rmse": (sum(r * r for r in residuals) / len(residuals)) ** 0.5}
