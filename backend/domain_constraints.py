"""
================================================================
 SIH26120 - SHARED DOMAIN CONSTRAINTS
 SINGLE SOURCE OF TRUTH for all operating bounds and units.
================================================================

OWNERSHIP: Domain (Avika) owns the VALUES in this file.
           AI/Twin (Anoop) and Backend (Pranav) IMPORT from here.
           Nobody hardcodes bounds anywhere else.

USAGE:
    from domain_constraints import BOUNDS, UNITS, validate_srp, validate_css

STATUS OF VALUES BELOW:
    SYNTHETIC ASSUMPTION - prototype modeling bounds only.
    These are NOT Baghewala operating limits and must not be
    presented as such. Replace with field/equipment-specific
    limits if/when obtained.
================================================================
"""

# ================================================================
# CANONICAL UNITS - all modules must use exactly these
# ================================================================
UNITS = {
    "steam_rate": "t/h",                 # tonnes per hour
    "steam_temperature": "degC",
    "injection_pressure": "MPa",
    "injection_duration": "h",           # hours
    "soak_duration": "h",                # hours
    "spm": "strokes/min",
    "stroke_length": "m",
    "pump_load": "%",
    "production_rate": "bopd",
    "fluid_level": "m",
    "energy": "kWh/day",
    "viscosity": "cp",
}

# ================================================================
# PROTOTYPE BOUNDS (SYNTHETIC ASSUMPTION - owned by Domain/Avika)
# ================================================================
BOUNDS = {
    "steam_rate_tph":          {"min": 5.0,   "max": 30.0},
    "steam_temperature_C":     {"min": 200.0, "max": 300.0},
    "injection_pressure_MPa":  {"min": 1.0,   "max": 10.0},
    "injection_duration_hr":   {"min": 2.0,   "max": 12.0},
    "soak_duration_hr":        {"min": 6.0,   "max": 72.0},
    "spm":                     {"min": 2.0,   "max": 10.0},
    "stroke_length_m":         {"min": 1.0,   "max": 3.0},
    "pump_load_pct":           {"min": 0.0,   "max": 85.0},
}

VALID_PHASES = {"INJECTION", "SOAK", "PRODUCTION"}

# Conversion factor: 1 tonne of water = ~6.29 bbl cold water equivalent (CWE)
TONNE_TO_BBL_CWE = 6.29

# Tolerance for saturated-steam temperature/pressure consistency check
SATURATION_TOLERANCE_PCT = 35.0


# ================================================================
# SATURATED STEAM CONSISTENCY
# ================================================================
def saturation_pressure_MPa(temp_C: float) -> float:
    """
    Approximate saturated-steam pressure for a given temperature.

    Simplified correlation valid over ~200-300 degC:
        P_sat (MPa) ~= 0.1 * (T/100)^4
    Check: 200C -> 1.6 MPa (actual ~1.55), 250C -> 3.9 (actual ~3.97),
           300C -> 8.1 (actual ~8.59). Good enough for prototype gating.

    ASSUMPTION: simplified correlation, not steam-table accurate.
    """
    return 0.1 * (temp_C / 100.0) ** 4


def check_steam_TP_consistency(temp_C: float, pressure_MPa: float) -> tuple:
    """
    Reject physically contradictory steam temperature/pressure pairs.
    Returns (is_consistent: bool, reason: str)
    """
    p_sat = saturation_pressure_MPa(temp_C)
    deviation_pct = abs(pressure_MPa - p_sat) / p_sat * 100.0
    if deviation_pct > SATURATION_TOLERANCE_PCT:
        return False, (
            f"Steam T/P pair physically inconsistent: at {temp_C:.0f} degC "
            f"saturation pressure is ~{p_sat:.2f} MPa, but {pressure_MPa:.2f} MPa "
            f"was given ({deviation_pct:.0f}% deviation, limit "
            f"{SATURATION_TOLERANCE_PCT:.0f}%)."
        )
    return True, "OK"


# ================================================================
# VALIDATORS (signatures match Avika's domain validator)
# ================================================================
def _in_range(value, key):
    b = BOUNDS[key]
    return b["min"] <= value <= b["max"]


def validate_srp(spm: float, stroke_length: float, pump_load: float) -> tuple:
    """Returns (is_valid: bool, reason: str)"""
    if not _in_range(spm, "spm"):
        return False, f"SPM {spm} outside bounds {BOUNDS['spm']}"
    if not _in_range(stroke_length, "stroke_length_m"):
        return False, f"Stroke length {stroke_length} m outside bounds {BOUNDS['stroke_length_m']}"
    if not _in_range(pump_load, "pump_load_pct"):
        return False, f"Pump load {pump_load}% outside bounds {BOUNDS['pump_load_pct']}"
    return True, "OK"


def validate_css(steam_rate: float, steam_temp: float, pressure: float) -> tuple:
    """Returns (is_valid: bool, reason: str)"""
    if not _in_range(steam_rate, "steam_rate_tph"):
        return False, f"Steam rate {steam_rate} t/h outside bounds {BOUNDS['steam_rate_tph']}"
    if not _in_range(steam_temp, "steam_temperature_C"):
        return False, f"Steam temperature {steam_temp} degC outside bounds {BOUNDS['steam_temperature_C']}"
    if not _in_range(pressure, "injection_pressure_MPa"):
        return False, f"Injection pressure {pressure} MPa outside bounds {BOUNDS['injection_pressure_MPa']}"
    ok, reason = check_steam_TP_consistency(steam_temp, pressure)
    if not ok:
        return False, reason
    return True, "OK"


def validate_durations(injection_duration_hr: float, soak_duration_hr: float) -> tuple:
    """Returns (is_valid: bool, reason: str)"""
    if not _in_range(injection_duration_hr, "injection_duration_hr"):
        return False, f"Injection duration {injection_duration_hr} h outside bounds {BOUNDS['injection_duration_hr']}"
    if not _in_range(soak_duration_hr, "soak_duration_hr"):
        return False, f"Soak duration {soak_duration_hr} h outside bounds {BOUNDS['soak_duration_hr']}"
    return True, "OK"


# ================================================================
# SELF-TEST  -->  run: python domain_constraints.py
# ================================================================
if __name__ == "__main__":
    print("Saturated steam reference (simplified correlation):")
    for t in [200, 225, 250, 275, 300]:
        print(f"  {t} degC -> ~{saturation_pressure_MPa(t):.2f} MPa")

    print("\nValidator checks:")
    print("  Valid CSS (20 t/h, 250C, 4.0 MPa):", validate_css(20, 250, 4.0))
    print("  Bad T/P  (20 t/h, 250C, 1.2 MPa):", validate_css(20, 250, 1.2))
    print("  Out of range (40 t/h, 250C, 4 MPa):", validate_css(40, 250, 4.0))
    print("  Valid SRP (5 spm, 2.0 m, 60%):", validate_srp(5, 2.0, 60))
    print("  Bad SRP (12 spm, 2.0 m, 60%):", validate_srp(12, 2.0, 60))