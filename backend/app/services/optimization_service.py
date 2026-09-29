from typing import Any

from api_interface import (
    api_get_recommendation,
    api_optimize_css,
    api_optimize_srp,
)
from domain_constraints import UNITS


def _handle_model_response(response: dict[str, Any]) -> dict[str, Any]:
    if response.get("status") != "ok":
        message = response.get("message", "Model execution failed.")

        missing_fields = response.get("missing_fields")
        if missing_fields:
            message = f"{message} Missing fields: {', '.join(missing_fields)}"

        raise ValueError(message)

    return response


def run_optimization(
    well_state: dict[str, Any],
    operation_type: str,
    objective: str,
) -> dict[str, Any]:

    if operation_type == "CSS":
        optimization = api_optimize_css(
            well_state,
            objective=objective,
        )

        optimization = _handle_model_response(optimization)

        recommendation = {
            "recommended_action": "Use the optimized CSS parameters.",
            "optimal_params": optimization["optimal_params"],
            "data_tag": "MODEL_OUTPUT",
        }

        objective_used = objective

    elif operation_type == "SRP":
        optimization = api_optimize_srp(
            well_state,
        )

        optimization = _handle_model_response(optimization)

        recommendation = api_get_recommendation(
            well_state,
        )

        recommendation = _handle_model_response(recommendation)

        objective_used = "maximize_production_with_safety_limits"

    else:
        raise ValueError("operation_type must be CSS or SRP.")

    return {
        "well_id": well_state["well_id"],
        "operation_type": operation_type,
        "objective_used": objective_used,
        "optimization": optimization,
        "recommendation": recommendation,
        "units": UNITS,
        "data_notice": "Model outputs use synthetic data and prototype assumptions.",
    }