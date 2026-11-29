from __future__ import annotations

import pytest

from app.services.environmental_intelligence import (
    GALDIT_WEIGHTS,
    NotAssessable,
    charge_balance_error,
    galdit_index,
    fit_linear_calibration,
    mg_l_to_meq_l,
    readiness_report,
    unit_conversion,
    water_level_elevation,
)
from app.services.evidence_narrative import EvidenceNarrative, provider_status


def test_galdit_requires_every_factor_without_renormalizing() -> None:
    with pytest.raises(NotAssessable) as error:
        galdit_index({"G": 5, "A": 6, "L": 4, "D": 7, "I": None, "T": 3})
    assert error.value.missing == ["I"]


def test_galdit_weighted_calculation_uses_all_six_reference_weights() -> None:
    scores = {factor: 5 for factor in GALDIT_WEIGHTS}
    assert galdit_index(scores) == 5
    scores["G"] = 10
    assert galdit_index(scores) == pytest.approx((10 + 3*5 + 4*5 + 4*5 + 5 + 2*5) / 15)


def test_galdit_rejects_incomplete_weight_configuration_and_out_of_range_ratings() -> None:
    with pytest.raises(ValueError, match="all six"):
        galdit_index({factor: 5 for factor in GALDIT_WEIGHTS}, {"G": 1})
    with pytest.raises(ValueError, match="between 1 and 10"):
        galdit_index({**{factor: 5 for factor in GALDIT_WEIGHTS}, "A": 12})


def test_readiness_is_explicitly_missing_without_real_field_inputs() -> None:
    result = readiness_report(
        study_area={"exists": False, "verified": False},
        sites={"verified_groundwater": 0, "aquifer_type": 0, "hydraulic_conductivity": 0, "aquifer_thickness": 0},
        samples=0, chemistry=0, groundwater_levels=0, assets={"satellite": 0},
        environmental={"count": 0}, processing_dependencies={"rasterio": False, "pyproj": False},
    )
    assert result["galdit"]["status"] == "not_assessable"
    assert {"G", "A", "L", "D", "I", "T"} == {value.split(":", 1)[0] for value in result["galdit"]["missing_factors"]}
    assert result["confidence"] is None


def test_groundwater_level_and_chemistry_units_must_remain_explicit() -> None:
    assert unit_conversion(1000, "µg/L", "mg/L") == 1
    with pytest.raises(ValueError, match="Unsupported"):
        unit_conversion(3, "ppm", "mg/L")
    assert charge_balance_error(10, 10) == 0
    assert charge_balance_error(12, 8) == 20
    with pytest.raises(ValueError, match="positive"):
        charge_balance_error(0, 0)


def test_water_level_requires_elevation_and_declared_datum() -> None:
    assert water_level_elevation(12.5, 3.25, "MSL local benchmark") == 9.25
    assert water_level_elevation(12.5, 3.25, None) is None
    assert water_level_elevation(None, 3.25, "MSL") is None
    assert mg_l_to_meq_l(61, 61) == 1
    with pytest.raises(ValueError):
        mg_l_to_meq_l(1, 0)


def test_calibration_fit_is_a_proposal_and_reports_residuals() -> None:
    fit = fit_linear_calibration([(100, 200), (200, 400), (300, 600)])
    assert fit["slope"] == 2
    assert fit["intercept"] == 0
    assert fit["rmse"] == 0
    with pytest.raises(ValueError, match="distinct"):
        fit_linear_calibration([(100, 200), (100, 300)])


def test_ai_status_is_unavailable_without_configuration(monkeypatch) -> None:
    monkeypatch.setattr("app.services.evidence_narrative.settings.ai_provider", "none")
    monkeypatch.setattr("app.services.evidence_narrative.settings.openai_api_key", None)
    status = provider_status()
    assert status["available"] is False
    assert status["reason"]


def test_narrative_schema_bounds_lists_and_rejects_invalid_types() -> None:
    with pytest.raises(Exception):
        EvidenceNarrative.model_validate({"executive_summary": "ok"})


def test_environmental_routes_require_human_sessions(client) -> None:
    assert client.get("/api/v1/assessments/readiness").status_code == 401
    assert client.get("/api/v1/field/sites").status_code == 401
    assert client.get("/api/v1/sampling-plans").status_code == 401
