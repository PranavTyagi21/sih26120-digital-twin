from typing import Any

from api_interface import api_predict_css, api_predict_srp
from domain_constraints import (
    UNITS,
    validate_css,
    validate_durations,
    validate_srp,
)


def _ensure_allowed_parameters(
    parameter_overrides: dict[str, float],
    allowed_parameters: set[str],
) -> None:
    unknown_parameters = set(parameter_overrides) - allowed_parameters

    if unknown_parameters:
        names = ", ".join(sorted(unknown_parameters))
        raise ValueError(f"Unsupported parameter(s): {names}")


def _build_css_parameters(
    well_state: dict[str, Any],
    parameter_overrides: dict[str, float],
) -> dict[str, float]:
    css_history = well_state["css_history"]

    css_parameters = {
        "steam_rate_tph": css_history["last_steam_rate_tph"],
        "injection_duration_hr": css_history["last_injection_duration_hr"],
        "steam_temperature_C": css_history["last_steam_temperature_C"],
        "injection_pressure_MPa": css_history["last_injection_pressure_MPa"],
        "soak_duration_hr": css_history["last_soak_duration_hr"],
        "production_cutoff_bopd": 2.0,
    }

    _ensure_allowed_parameters(
        parameter_overrides,
        set(css_parameters),
    )

    css_parameters.update(parameter_overrides)

    return css_parameters


def _build_srp_parameters(
    well_state: dict[str, Any],
    parameter_overrides: dict[str, float],
) -> dict[str, float]:
    srp_current = well_state["srp_current"]

    srp_parameters = {
        "spm": srp_current["spm"],
        "stroke_length_m": srp_current["stroke_length_m"],
    }

    _ensure_allowed_parameters(
        parameter_overrides,
        set(srp_parameters),
    )

    srp_parameters.update(parameter_overrides)

    return srp_parameters


def _handle_model_response(response: dict[str, Any]) -> dict[str, Any]:
    if response.get("status") != "ok":
        message = response.get("message", "Model execution failed.")

        missing_fields = response.get("missing_fields")
        if missing_fields:
            message = f"{message} Missing fields: {', '.join(missing_fields)}"

        raise ValueError(message)

    return response


def run_simulation(
    well_state: dict[str, Any],
    operation_type: str,
    parameter_overrides: dict[str, float],
) -> dict[str, Any]:

    if operation_type == "CSS":
        parameters_used = _build_css_parameters(
            well_state,
            parameter_overrides,
        )

        is_valid, reason = validate_css(
            parameters_used["steam_rate_tph"],
            parameters_used["steam_temperature_C"],
            parameters_used["injection_pressure_MPa"],
        )

        if not is_valid:
            raise ValueError(reason)

        is_valid, reason = validate_durations(
            parameters_used["injection_duration_hr"],
            parameters_used["soak_duration_hr"],
        )

        if not is_valid:
            raise ValueError(reason)

        model_response = api_predict_css(
            well_state,
            parameters_used,
        )

    elif operation_type == "SRP":
        parameters_used = _build_srp_parameters(
            well_state,
            parameter_overrides,
        )

        is_valid, reason = validate_srp(
            parameters_used["spm"],
            parameters_used["stroke_length_m"],
            well_state["srp_current"]["pump_load_pct"],
        )

        if not is_valid:
            raise ValueError(reason)

        model_response = api_predict_srp(
            well_state,
            parameters_used,
        )

    else:
        raise ValueError("operation_type must be CSS or SRP.")

    model_response = _handle_model_response(model_response)

    return {
        "well_id": well_state["well_id"],
        "operation_type": operation_type,
        "parameters_used": parameters_used,
        "prediction": model_response,
        "units": UNITS,
        "data_notice": "Model outputs use synthetic data and prototype assumptions.",
    }