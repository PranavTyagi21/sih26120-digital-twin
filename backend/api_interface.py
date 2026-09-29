"""
================================================================
 SIH26120 - API INTERFACE LAYER (safety boundary for Backend)
 Author: Anoop (AI/ML + Digital Twin)

 PRANAV: import ONLY from this file. Do not import
 digital_twin_model.py or domain_constraints.py directly.

 This file guarantees:
   - No raw Python exceptions/stack traces ever reach the API layer
   - Every response is a plain JSON-serializable dict
   - Every response has a "status" field: "ok" or "error"
================================================================
"""

import traceback

from digital_twin_model import (
    get_well_twin_snapshot,
    predict_css,
    optimize_css,
    predict_srp,
    optimize_srp,
    get_recommendation,
)

# ----------------------------------------------------------------
# Required fields (dotted paths) - used to pre-check input before
# it ever reaches the model, so we can return a clean error message
# instead of a raw KeyError / stack trace.
# ----------------------------------------------------------------
REQUIRED_FIELDS = [
    "well_id",
    "operating_phase",
    "reservoir.current_temperature_C",
    "reservoir.initial_temperature_C",
    "fluid_properties.viscosity_cp_at_current_temp",
    "wellbore.fluid_level_m",
    "wellbore.pump_depth_m",
    "srp_current.spm",
    "srp_current.stroke_length_m",
    "srp_current.pump_load_pct",
    "srp_current.energy_consumption_kwh_day",
    "css_history.last_steam_rate_tph",
    "css_history.last_injection_duration_hr",
    "css_history.last_steam_temperature_C",
    "css_history.last_injection_pressure_MPa",
    "css_history.last_soak_duration_hr",
    "production.current_rate_bopd",
]


def _get_nested(d, dotted_path):
    node = d
    for key in dotted_path.split("."):
        if not isinstance(node, dict) or key not in node:
            return None, False
        node = node[key]
    return node, True


def _find_missing_fields(well_state: dict) -> list:
    missing = []
    for path in REQUIRED_FIELDS:
        _, found = _get_nested(well_state, path)
        if not found:
            missing.append(path)
    return missing


def _error_response(message: str, missing_fields=None) -> dict:
    return {
        "status": "error",
        "message": message,
        "missing_fields": missing_fields or [],
        "data_tag": "SYSTEM_ERROR",
    }


def _safe_run(fn, well_state: dict, *args, **kwargs) -> dict:
    """
    Wraps any model function so Pranav NEVER receives a raw exception.
    """
    missing = _find_missing_fields(well_state)
    if missing:
        return _error_response(
            "well_state is missing required fields. See 'missing_fields'.",
            missing,
        )
    try:
        result = fn(well_state, *args, **kwargs)
        return {"status": "ok", **result}
    except Exception as e:
        return _error_response(
            f"Internal model error: {str(e)}",
        ) | ({"trace": traceback.format_exc()} if _DEBUG else {})


_DEBUG = True  # Pranav: set False in production to hide stack traces


# ================================================================
# PUBLIC FUNCTIONS — Pranav calls these from his API routes
# ================================================================

def api_get_full_twin(well_state: dict, css_params: dict = None) -> dict:
    """
    Full digital twin snapshot: current state + CSS prediction +
    CSS optimization + SRP prediction + SRP optimization + recommendation.

    Route suggestion: POST /api/well/{well_id}/twin
    Body: well_state JSON (see SCHEMA.md)
    """
    return _safe_run(lambda ws: get_well_twin_snapshot(ws, css_params), well_state)


def api_predict_css(well_state: dict, css_params: dict) -> dict:
    """
    Route suggestion: POST /api/well/{well_id}/css/predict
    Body: { "well_state": {...}, "css_params": {...} }
    """
    return _safe_run(lambda ws: predict_css(ws, css_params), well_state)


def api_optimize_css(well_state: dict, objective: str = "net_value") -> dict:
    """
    Route suggestion: POST /api/well/{well_id}/css/optimize
    objective: "net_value" (default) or "min_sor"
    """
    return _safe_run(lambda ws: optimize_css(ws, objective), well_state)


def api_predict_srp(well_state: dict, srp_params: dict) -> dict:
    """
    Route suggestion: POST /api/well/{well_id}/srp/predict
    Body: { "well_state": {...}, "srp_params": {"spm":..., "stroke_length_m":...} }
    """
    return _safe_run(lambda ws: predict_srp(ws, srp_params), well_state)


def api_optimize_srp(well_state: dict) -> dict:
    """
    Route suggestion: POST /api/well/{well_id}/srp/optimize
    """
    return _safe_run(optimize_srp, well_state)


def api_get_recommendation(well_state: dict) -> dict:
    """
    Route suggestion: GET /api/well/{well_id}/recommendation
    This is the single field Kaushiki's dashboard "alert card" should show.
    """
    return _safe_run(get_recommendation, well_state)


def api_health_check() -> dict:
    """
    Route suggestion: GET /api/health/model
    Pranav should call this once at backend startup to confirm the
    ML classifier trains correctly and the model module loaded OK.
    """
    try:
        from digital_twin_model import get_srp_classifier
        clf = get_srp_classifier()
        return {
            "status": "ok",
            "model_loaded": True,
            "classifier_classes": clf.classes_.tolist(),
        }
    except Exception as e:
        return _error_response(f"Model failed to load: {str(e)}")


if __name__ == "__main__":
    import json

    print("=== HEALTH CHECK ===")
    print(json.dumps(api_health_check(), indent=2))

    print("\n=== MISSING FIELD TEST (should return clean error, not crash) ===")
    bad_state = {"well_id": "BGW-99", "operating_phase": "PRODUCTION"}
    print(json.dumps(api_get_full_twin(bad_state), indent=2))