from typing import Any

from digital_twin_model import (
    get_recommendation,
    optimize_css,
    optimize_srp,
    validate_well_state,
)
from domain_constraints import UNITS


def run_optimization(
    well_state: dict[str, Any],
    operation_type: str,
    objective: str,
) -> dict[str, Any]:
    is_valid, reason = validate_well_state(well_state)

    if not is_valid:
        raise ValueError(reason)

    if operation_type == "CSS":
        optimization = optimize_css(
            well_state,
            objective=objective,
        )
        recommendation = {
            "recommended_action": "Use the optimized CSS parameters.",
            "optimal_params": optimization["optimal_params"],
            "data_tag": "MODEL_OUTPUT",
        }
        objective_used = objective

    elif operation_type == "SRP":
        optimization = optimize_srp(well_state)
        recommendation = get_recommendation(well_state)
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