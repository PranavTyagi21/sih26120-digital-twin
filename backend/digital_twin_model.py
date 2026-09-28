"""
================================================================
 SIH26120 - Digital Twin Intelligence Layer  (v1.0 FINAL)
 Well-to-Surface Optimization: CSS + SRP for Baghewala Field
 Author: Anoop (AI/ML + Digital Twin)
================================================================

Requires: domain_constraints.py in the same folder.

UNITS (canonical, per Avika):
  steam_rate -> t/h | steam_temperature -> degC | injection_pressure -> MPa
  injection_duration -> h | soak_duration -> h | spm -> strokes/min
  stroke_length -> m | pump_load -> % | production_rate -> bopd
  fluid_level/depth -> m | energy -> kWh/day | viscosity -> cp

DATA LABELS (see "data_tag" in outputs):
  MODEL_OUTPUT / SYNTHETIC_DATA / ASSUMPTION
================================================================
"""

import numpy as np
from datetime import datetime, timezone
from sklearn.ensemble import RandomForestClassifier

from domain_constraints import (
    BOUNDS, UNITS, VALID_PHASES, TONNE_TO_BBL_CWE,
    validate_srp, validate_css, validate_durations,
    check_steam_TP_consistency, saturation_pressure_MPa,
)

CONFIG = {
    "ARRHENIUS_B_CONSTANT": 5200,
    "COOLING_TAU_BASE_HR": 360,
    "MAX_TEMP_RISE_C": 70,
    "REF_STEAM_TEMP_C": 250,
    "SOAK_HALF_LIFE_HR": 20,
    "PRODUCTION_DECLINE_RATE_PER_HR": 0.0006,
    "FILLAGE_LOW_RISK_THRESHOLD": 80,
    "FILLAGE_MED_RISK_THRESHOLD": 50,
    "OIL_VALUE_PER_BBL": 60,
    "STEAM_COST_PER_BBL_CWE": 8,
    "OPPORTUNITY_COST_WEIGHT": 1.0,
}

RISK_LABELS = {0: "LOW", 1: "MEDIUM", 2: "HIGH"}


def validate_well_state(well_state: dict) -> tuple:
    phase = well_state.get("operating_phase", "PRODUCTION")
    if phase not in VALID_PHASES:
        return False, f"Invalid operating_phase '{phase}'."
    srp = well_state["srp_current"]
    ok, reason = validate_srp(srp["spm"], srp["stroke_length_m"], srp["pump_load_pct"])
    if not ok:
        return False, reason
    css = well_state["css_history"]
    ok, reason = validate_css(css["last_steam_rate_tph"], css["last_steam_temperature_C"], css["last_injection_pressure_MPa"])
    if not ok:
        return False, reason
    ok, reason = validate_durations(css["last_injection_duration_hr"], css["last_soak_duration_hr"])
    if not ok:
        return False, reason
    return True, "OK"


def celsius_to_kelvin(t_c):
    return t_c + 273.15


def arrhenius_viscosity(mu_ref, t_ref_c, t_c, b=CONFIG["ARRHENIUS_B_CONSTANT"]):
    t_ref_k = celsius_to_kelvin(t_ref_c)
    t_k = celsius_to_kelvin(t_c)
    return mu_ref * np.exp(b * (1 / t_k - 1 / t_ref_k))


def reservoir_temperature_curve(t_start, t_baseline, steam_rate_tph, injection_duration_hr,
                                 steam_temperature_C, injection_pressure_MPa,
                                 hours_array, soak_duration_hr):
    steam_tonnes = steam_rate_tph * injection_duration_hr
    steam_volume_bbl_cwe = steam_tonnes * TONNE_TO_BBL_CWE

    temp_factor = steam_temperature_C / CONFIG["REF_STEAM_TEMP_C"]
    pressure_factor = (injection_pressure_MPa / 4.0) ** 0.3

    max_heat_gain = (CONFIG["MAX_TEMP_RISE_C"]
                     * (1 - np.exp(-steam_volume_bbl_cwe / 900))
                     * pressure_factor
                     * temp_factor)

    soak_realization = 1 - np.exp(-soak_duration_hr / CONFIG["SOAK_HALF_LIFE_HR"])
    heat_gain = max_heat_gain * soak_realization

    t_peak = t_start + heat_gain
    tau = CONFIG["COOLING_TAU_BASE_HR"]
    t_curve = t_baseline + (t_peak - t_baseline) * np.exp(-hours_array / tau)
    return t_curve, t_peak, steam_volume_bbl_cwe


def production_rate_curve(t_curve, mu_ref, t_ref_c, q_ref_bopd, hours_array):
    mu_curve = arrhenius_viscosity(mu_ref, t_ref_c, t_curve)
    mobility_factor = mu_ref / mu_curve
    decline = np.exp(-CONFIG["PRODUCTION_DECLINE_RATE_PER_HR"] * hours_array)
    q_curve = q_ref_bopd * mobility_factor * decline
    return q_curve, mu_curve


def compute_fillage_and_load(well_state, spm, stroke_length_m):
    mu_current = well_state["fluid_properties"]["viscosity_cp_at_current_temp"]
    current_spm = well_state["srp_current"]["spm"]
    current_stroke = well_state["srp_current"]["stroke_length_m"]
    current_load = well_state["srp_current"]["pump_load_pct"]

    inferred_current_fillage = np.clip(100 - max(0, current_load - 50) * 1.5, 10, 100)
    calib_const = inferred_current_fillage * current_spm * current_stroke * mu_current / 100

    displacement = spm * stroke_length_m
    fillage_pct = np.clip(100 * calib_const / (displacement * mu_current), 0, 100)

    impact_penalty = max(0, (80 - fillage_pct)) * 0.4
    base_load = 35 + 0.3 * (well_state["wellbore"]["fluid_level_m"] /
                             well_state["wellbore"]["pump_depth_m"]) * 100
    rod_load_pct = float(np.clip(base_load + impact_penalty, 0, 100))

    return float(fillage_pct), rod_load_pct


def simulate_css_cycle(well_state, css_params, max_hours=1200):
    ok, reason = check_steam_TP_consistency(css_params["steam_temperature_C"], css_params["injection_pressure_MPa"])
    if not ok:
        return {"error": reason, "valid": False}

    t_baseline = well_state["reservoir"]["initial_temperature_C"]
    t_ref_c = well_state["reservoir"]["current_temperature_C"]
    mu_ref = well_state["fluid_properties"]["viscosity_cp_at_current_temp"]
    q_ref = well_state["production"]["current_rate_bopd"]

    injection_hr = css_params["injection_duration_hr"]
    soak_hr = css_params["soak_duration_hr"]
    shut_in_hr = injection_hr + soak_hr

    total_hours = int(shut_in_hr + max_hours)
    hours = np.arange(0, total_hours)

    t_curve, t_peak, steam_volume_bbl_cwe = reservoir_temperature_curve(
        t_ref_c, t_baseline,
        css_params["steam_rate_tph"], injection_hr,
        css_params["steam_temperature_C"], css_params["injection_pressure_MPa"],
        hours, soak_hr
    )
    q_curve_raw, mu_curve = production_rate_curve(t_curve, mu_ref, t_ref_c, q_ref, hours)
    q_curve = np.where(hours < shut_in_hr, 0.0, q_curve_raw)

    current_spm = well_state["srp_current"]["spm"]
    current_stroke = well_state["srp_current"]["stroke_length_m"]
    current_fillage, _ = compute_fillage_and_load(well_state, current_spm, current_stroke)
    pump_capacity_bopd = q_ref / max(current_fillage / 100, 0.01)
    q_curve = np.minimum(q_curve, pump_capacity_bopd)

    cutoff = css_params.get("production_cutoff_bopd", 2.0)
    production_phase_mask = hours >= shut_in_hr
    below = np.where(production_phase_mask & (q_curve < cutoff))[0]
    cycle_end_hr = int(below[0]) if len(below) > 0 else total_hours

    q_trim = q_curve[:cycle_end_hr]
    t_trim = t_curve[:cycle_end_hr]
    mu_trim = mu_curve[:cycle_end_hr]
    hours_trim = hours[:cycle_end_hr]

    total_oil_bbl = float(np.sum(q_trim) / 24.0)
    sor = steam_volume_bbl_cwe / total_oil_bbl if total_oil_bbl > 0 else float("inf")

    return {
        "valid": True,
        "hours": hours_trim.tolist(),
        "injection_duration_hr": injection_hr,
        "soak_duration_hr": soak_hr,
        "production_start_hr": shut_in_hr,
        "temperature_curve_C": np.round(t_trim, 1).tolist(),
        "viscosity_curve_cp": np.round(mu_trim, 1).tolist(),
        "production_curve_bopd": np.round(q_trim, 2).tolist(),
        "pump_capacity_bopd": round(pump_capacity_bopd, 2),
        "steam_volume_bbl_cwe": round(steam_volume_bbl_cwe, 1),
        "steam_tonnes": round(css_params["steam_rate_tph"] * injection_hr, 1),
        "expected_total_oil_bbl": round(total_oil_bbl, 1),
        "expected_SOR": round(sor, 2),
        "expected_cycle_length_hr": cycle_end_hr,
    }


def _generate_synthetic_srp_training_data(n=500, seed=42):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for _ in range(n):
        fillage = rng.uniform(10, 100)
        load = rng.uniform(30, 100)
        spm = rng.uniform(BOUNDS["spm"]["min"], BOUNDS["spm"]["max"])
        visc = rng.uniform(50, 1500)
        if fillage >= CONFIG["FILLAGE_LOW_RISK_THRESHOLD"]:
            risk = 0
        elif fillage >= CONFIG["FILLAGE_MED_RISK_THRESHOLD"]:
            risk = 1
        else:
            risk = 2
        if load > 85 and risk == 0:
            risk = 1
        X.append([fillage, load, spm, visc])
        y.append(risk)
    return np.array(X), np.array(y)


_srp_classifier = None


def get_srp_classifier():
    global _srp_classifier
    if _srp_classifier is None:
        X, y = _generate_synthetic_srp_training_data()
        clf = RandomForestClassifier(n_estimators=80, random_state=42)
        clf.fit(X, y)
        _srp_classifier = clf
    return _srp_classifier


def predict_css(well_state, css_params):
    sim = simulate_css_cycle(well_state, css_params)
    return {
        "well_id": well_state.get("well_id", "UNKNOWN"),
        "predicted": sim,
        "data_tag": "MODEL_OUTPUT",
        "based_on": "SYNTHETIC_DATA / PHYSICS_MODEL",
    }


def optimize_css(well_state, objective="net_value"):
    rate_range = np.linspace(BOUNDS["steam_rate_tph"]["min"], BOUNDS["steam_rate_tph"]["max"], 5)
    duration_range = np.linspace(BOUNDS["injection_duration_hr"]["min"], BOUNDS["injection_duration_hr"]["max"], 5)
    temp_range = np.linspace(BOUNDS["steam_temperature_C"]["min"], BOUNDS["steam_temperature_C"]["max"], 5)
    soak_range = np.linspace(BOUNDS["soak_duration_hr"]["min"], BOUNDS["soak_duration_hr"]["max"], 10)

    current_rate = well_state["production"]["current_rate_bopd"]

    def value_of(sim):
        oil_value = sim["expected_total_oil_bbl"] * CONFIG["OIL_VALUE_PER_BBL"]
        steam_cost = sim["steam_volume_bbl_cwe"] * CONFIG["STEAM_COST_PER_BBL_CWE"]
        downtime_days = sim["production_start_hr"] / 24.0
        opportunity_cost = current_rate * CONFIG["OIL_VALUE_PER_BBL"] * downtime_days * CONFIG["OPPORTUNITY_COST_WEIGHT"]
        return oil_value - steam_cost - opportunity_cost

    def score(sim):
        if objective == "min_sor":
            return -sim["expected_SOR"]
        return value_of(sim)

    best = None
    skipped_inconsistent = 0
    for rate in rate_range:
        for dur in duration_range:
            for temp in temp_range:
                pressure = float(np.clip(saturation_pressure_MPa(temp),
                                          BOUNDS["injection_pressure_MPa"]["min"],
                                          BOUNDS["injection_pressure_MPa"]["max"]))
                ok, _ = check_steam_TP_consistency(temp, pressure)
                if not ok:
                    skipped_inconsistent += 1
                    continue
                for st in soak_range:
                    params = {
                        "steam_rate_tph": float(rate),
                        "injection_duration_hr": float(dur),
                        "steam_temperature_C": float(temp),
                        "injection_pressure_MPa": pressure,
                        "soak_duration_hr": float(st),
                        "production_cutoff_bopd": 2.0,
                    }
                    sim = simulate_css_cycle(well_state, params)
                    if not sim.get("valid", False):
                        continue
                    s = score(sim)
                    if best is None or s > best["score"]:
                        best = {"params": params, "sim": sim, "score": s}

    baseline_params = {
        "steam_rate_tph": well_state["css_history"]["last_steam_rate_tph"],
        "injection_duration_hr": well_state["css_history"]["last_injection_duration_hr"],
        "steam_temperature_C": well_state["css_history"]["last_steam_temperature_C"],
        "injection_pressure_MPa": well_state["css_history"]["last_injection_pressure_MPa"],
        "soak_duration_hr": well_state["css_history"]["last_soak_duration_hr"],
        "production_cutoff_bopd": 2.0,
    }
    baseline_sim = simulate_css_cycle(well_state, baseline_params)

    best_net = value_of(best["sim"])
    base_net = value_of(baseline_sim)

    sor_reduction_pct = 100 * (baseline_sim["expected_SOR"] - best["sim"]["expected_SOR"]) / baseline_sim["expected_SOR"]
    oil_gain_pct = 100 * (best["sim"]["expected_total_oil_bbl"] - baseline_sim["expected_total_oil_bbl"]) / baseline_sim["expected_total_oil_bbl"]
    net_gain_pct = 100 * (best_net - base_net) / abs(base_net) if base_net != 0 else 0.0

    return {
        "well_id": well_state.get("well_id", "UNKNOWN"),
        "objective_used": objective,
        "optimal_params": {k: round(v, 2) for k, v in best["params"].items() if k != "production_cutoff_bopd"},
        "expected_SOR": best["sim"]["expected_SOR"],
        "expected_total_oil_bbl": best["sim"]["expected_total_oil_bbl"],
        "expected_steam_volume_bbl_cwe": best["sim"]["steam_volume_bbl_cwe"],
        "baseline_comparison": {
            "baseline_SOR": baseline_sim["expected_SOR"],
            "baseline_total_oil_bbl": baseline_sim["expected_total_oil_bbl"],
            "baseline_steam_volume_bbl_cwe": baseline_sim["steam_volume_bbl_cwe"],
        },
        "improvement_vs_current": {
            "SOR_reduction_pct": round(sor_reduction_pct, 1),
            "oil_gain_pct": round(oil_gain_pct, 1),
            "net_value_gain_pct": round(net_gain_pct, 1),
        },
        "skipped_physically_inconsistent_combinations": skipped_inconsistent,
        "data_tag": "MODEL_OUTPUT",
        "note": "Economic constants are ASSUMPTIONS pending domain confirmation.",
    }


def predict_srp(well_state, srp_params):
    phase = well_state.get("operating_phase", "PRODUCTION")
    if phase != "PRODUCTION":
        return {
            "well_id": well_state.get("well_id", "UNKNOWN"),
            "predicted": {
                "pump_fillage_pct": None, "rod_load_pct": None, "floating_risk": "N/A",
                "estimated_production_bopd": 0.0, "estimated_energy_kwh_day": 0.0,
                "note": f"Well is in {phase} phase - SRP not producing.",
            },
            "data_tag": "MODEL_OUTPUT",
        }

    spm, stroke = srp_params["spm"], srp_params["stroke_length_m"]
    fillage, rod_load = compute_fillage_and_load(well_state, spm, stroke)
    mu = well_state["fluid_properties"]["viscosity_cp_at_current_temp"]

    clf = get_srp_classifier()
    risk_class = clf.predict([[fillage, rod_load, spm, mu]])[0]
    risk_label = RISK_LABELS[risk_class]

    current_spm = well_state["srp_current"]["spm"]
    current_stroke = well_state["srp_current"]["stroke_length_m"]
    current_rate = well_state["production"]["current_rate_bopd"]
    current_energy = well_state["srp_current"]["energy_consumption_kwh_day"]
    current_fillage, current_load = compute_fillage_and_load(well_state, current_spm, current_stroke)

    k_prod = current_rate / max((current_spm * current_stroke * (current_fillage / 100)), 1e-6)
    est_production = k_prod * spm * stroke * (fillage / 100)

    k_energy = current_energy / max((current_spm * current_stroke * (1 + current_load / 100)), 1e-6)
    est_energy = k_energy * spm * stroke * (1 + rod_load / 100)

    return {
        "well_id": well_state.get("well_id", "UNKNOWN"),
        "predicted": {
            "pump_fillage_pct": round(fillage, 1),
            "rod_load_pct": round(rod_load, 1),
            "floating_risk": risk_label,
            "estimated_production_bopd": round(est_production, 2),
            "estimated_energy_kwh_day": round(est_energy, 2),
        },
        "data_tag": "MODEL_OUTPUT",
        "based_on": "SELF_CALIBRATED_PHYSICS + ML_CLASSIFIER (SYNTHETIC_DATA)",
    }


def optimize_srp(well_state):
    phase = well_state.get("operating_phase", "PRODUCTION")
    if phase != "PRODUCTION":
        return {"well_id": well_state.get("well_id", "UNKNOWN"), "optimal_params": None,
                "note": f"Well is in {phase} phase.", "data_tag": "MODEL_OUTPUT"}

    spm_range = np.linspace(BOUNDS["spm"]["min"], BOUNDS["spm"]["max"], 14)
    stroke_range = np.linspace(BOUNDS["stroke_length_m"]["min"], BOUNDS["stroke_length_m"]["max"], 8)
    max_rod_load_pct = BOUNDS["pump_load_pct"]["max"]

    best = None
    for spm in spm_range:
        for stroke in stroke_range:
            pred = predict_srp(well_state, {"spm": float(spm), "stroke_length_m": float(stroke)})
            p = pred["predicted"]
            if p["rod_load_pct"] is None:
                continue
            if p["rod_load_pct"] <= max_rod_load_pct and p["floating_risk"] != "HIGH":
                if best is None or p["estimated_production_bopd"] > best["pred"]["predicted"]["estimated_production_bopd"]:
                    best = {"params": {"spm": float(spm), "stroke_length_m": float(stroke)}, "pred": pred}

    if best is None:
        best = {"params": {"spm": BOUNDS["spm"]["min"], "stroke_length_m": BOUNDS["stroke_length_m"]["min"]},
                "pred": predict_srp(well_state, {"spm": BOUNDS["spm"]["min"], "stroke_length_m": BOUNDS["stroke_length_m"]["min"]})}

    current_params = {"spm": well_state["srp_current"]["spm"], "stroke_length_m": well_state["srp_current"]["stroke_length_m"]}
    current_pred = predict_srp(well_state, current_params)

    prod_change_pct = 100 * (best["pred"]["predicted"]["estimated_production_bopd"] -
                              current_pred["predicted"]["estimated_production_bopd"]) / max(current_pred["predicted"]["estimated_production_bopd"], 1e-6)
    energy_change_pct = 100 * (current_pred["predicted"]["estimated_energy_kwh_day"] -
                                best["pred"]["predicted"]["estimated_energy_kwh_day"]) / max(current_pred["predicted"]["estimated_energy_kwh_day"], 1e-6)

    return {
        "well_id": well_state.get("well_id", "UNKNOWN"),
        "optimal_params": {k: round(v, 2) for k, v in best["params"].items()},
        "predicted_result": best["pred"]["predicted"],
        "improvement_vs_current": {
            "production_change_pct": round(prod_change_pct, 1),
            "energy_savings_pct": round(energy_change_pct, 1),
            "risk_change": f'{current_pred["predicted"]["floating_risk"]} -> {best["pred"]["predicted"]["floating_risk"]}',
        },
        "data_tag": "MODEL_OUTPUT",
    }


def get_recommendation(well_state):
    phase = well_state.get("operating_phase", "PRODUCTION")
    if phase != "PRODUCTION":
        return {
            "well_id": well_state.get("well_id", "UNKNOWN"), "priority": "LOW",
            "issue_detected": f"Well currently in {phase} phase",
            "recommended_action": "No SRP action needed - well is shut-in.",
            "reasoning": f"Operating phase is {phase}; production begins only after soak completes.",
            "estimated_improvement": None, "data_tag": "MODEL_OUTPUT",
        }

    current_params = {"spm": well_state["srp_current"]["spm"], "stroke_length_m": well_state["srp_current"]["stroke_length_m"]}
    current_pred = predict_srp(well_state, current_params)["predicted"]
    srp_opt = optimize_srp(well_state)

    if current_pred["floating_risk"] in ("MEDIUM", "HIGH"):
        priority = "HIGH" if current_pred["floating_risk"] == "HIGH" else "MEDIUM"
        action = (f"Adjust SPM from {current_params['spm']} to {srp_opt['optimal_params']['spm']}; "
                  f"stroke length to {srp_opt['optimal_params']['stroke_length_m']}m")
        reasoning = (f"Pump fillage estimated at {current_pred['pump_fillage_pct']:.0f}%, indicating "
                     f"{current_pred['floating_risk'].lower()} risk of rod floating/impact loading.")
    else:
        priority = "LOW"
        action = "Maintain current SRP settings"
        reasoning = "Pump fillage and rod load are within safe operating range."

    return {
        "well_id": well_state.get("well_id", "UNKNOWN"), "priority": priority,
        "issue_detected": f"Floating risk: {current_pred['floating_risk']}",
        "recommended_action": action, "reasoning": reasoning,
        "estimated_improvement": srp_opt["improvement_vs_current"], "data_tag": "MODEL_OUTPUT",
    }


def get_well_twin_snapshot(well_state, css_params=None):
    is_valid, reason = validate_well_state(well_state)
    css_params = css_params or {
        "steam_rate_tph": well_state["css_history"]["last_steam_rate_tph"],
        "injection_duration_hr": well_state["css_history"]["last_injection_duration_hr"],
        "steam_temperature_C": well_state["css_history"]["last_steam_temperature_C"],
        "injection_pressure_MPa": well_state["css_history"]["last_injection_pressure_MPa"],
        "soak_duration_hr": well_state["css_history"]["last_soak_duration_hr"],
        "production_cutoff_bopd": 2.0,
    }
    srp_current_params = {"spm": well_state["srp_current"]["spm"], "stroke_length_m": well_state["srp_current"]["stroke_length_m"]}

    return {
        "well_id": well_state.get("well_id", "UNKNOWN"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "validation": {"is_valid": is_valid, "reason": reason},
        "units": UNITS,
        "current_state": well_state,
        "css_prediction": predict_css(well_state, css_params),
        "css_optimization": optimize_css(well_state),
        "srp_prediction": predict_srp(well_state, srp_current_params),
        "srp_optimization": optimize_srp(well_state),
        "recommendation": get_recommendation(well_state),
    }


if __name__ == "__main__":
    import json

    well_state_1 = {
        "well_id": "BGW-07", "operating_phase": "PRODUCTION", "timestamp": "2024-06-01T10:00:00Z",
        "reservoir": {"current_temperature_C": 62.5, "initial_temperature_C": 47.0,
                      "days_since_steam_injection": 12, "reservoir_pressure_psi": 180},
        "fluid_properties": {"api_gravity": 18.0, "viscosity_cp_at_current_temp": 850, "water_cut_pct": 15},
        "wellbore": {"fluid_level_m": 320, "pump_depth_m": 450},
        "srp_current": {"spm": 5.0, "stroke_length_m": 2.5, "pump_load_pct": 78, "energy_consumption_kwh_day": 42},
        "css_history": {"last_steam_rate_tph": 18, "last_injection_duration_hr": 8, "last_steam_temperature_C": 240,
                         "last_injection_pressure_MPa": 3.5, "last_soak_duration_hr": 48, "last_cycle_SOR": 3.8},
        "production": {"current_rate_bopd": 6.2, "cumulative_this_cycle_bbl": 210},
    }

    well_state_2 = {
        "well_id": "BGW-12", "operating_phase": "SOAK", "timestamp": "2024-06-01T10:00:00Z",
        "reservoir": {"current_temperature_C": 95.0, "initial_temperature_C": 48.0,
                      "days_since_steam_injection": 3, "reservoir_pressure_psi": 210},
        "fluid_properties": {"api_gravity": 17.5, "viscosity_cp_at_current_temp": 180, "water_cut_pct": 20},
        "wellbore": {"fluid_level_m": 150, "pump_depth_m": 420},
        "srp_current": {"spm": 3.5, "stroke_length_m": 2.2, "pump_load_pct": 55, "energy_consumption_kwh_day": 30},
        "css_history": {"last_steam_rate_tph": 15, "last_injection_duration_hr": 6, "last_steam_temperature_C": 225,
                         "last_injection_pressure_MPa": 2.6, "last_soak_duration_hr": 36, "last_cycle_SOR": 3.1},
        "production": {"current_rate_bopd": 12.5, "cumulative_this_cycle_bbl": 40},
    }

    well_state_3 = {
        "well_id": "BGW-21", "operating_phase": "PRODUCTION", "timestamp": "2024-06-01T10:00:00Z",
        "reservoir": {"current_temperature_C": 88.0, "initial_temperature_C": 47.5,
                      "days_since_steam_injection": 8, "reservoir_pressure_psi": 205},
        "fluid_properties": {"api_gravity": 18.5, "viscosity_cp_at_current_temp": 260, "water_cut_pct": 18},
        "wellbore": {"fluid_level_m": 140, "pump_depth_m": 430},
        "srp_current": {"spm": 3.0, "stroke_length_m": 2.0, "pump_load_pct": 52, "energy_consumption_kwh_day": 26},
        "css_history": {"last_steam_rate_tph": 14, "last_injection_duration_hr": 6, "last_steam_temperature_C": 215,
                         "last_injection_pressure_MPa": 2.3, "last_soak_duration_hr": 30, "last_cycle_SOR": 3.0},
        "production": {"current_rate_bopd": 9.8, "cumulative_this_cycle_bbl": 95},
    }

    cases = [
        ("TEST CASE 1: BGW-07", well_state_1),
        ("TEST CASE 2: BGW-12 (SOAK)", well_state_2),
        ("TEST CASE 3: BGW-21", well_state_3),
    ]

    results = {}
    for title, ws in cases:
        print("\n" + "=" * 70)
        print(title)
        print("=" * 70)
        res = get_well_twin_snapshot(ws)
        results[ws["well_id"]] = res
        print(f"Validation: {res['validation']}")
        print(f"CSS optimal: {res['css_optimization']['optimal_params']}")
        print(f"SRP prediction: {res['srp_prediction']['predicted']}")
        print(f"Recommendation: {res['recommendation']['recommended_action']}")

    for i, (title, ws) in enumerate(cases, start=1):
        with open(f"sample_request_case{i}.json", "w") as f:
            json.dump(ws, f, indent=2)
        with open(f"sample_response_case{i}.json", "w") as f:
            json.dump(results[ws["well_id"]], f, indent=2)

    print("\n✅ Done. Sample JSON files saved (cases 1-3).")