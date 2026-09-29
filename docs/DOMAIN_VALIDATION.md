# Domain Validation Reference

## 1. Purpose

This document defines the domain-level operating parameters, units, prototype modeling bounds, validation rules, and operational assumptions for the Digital Twin prototype for CSS and SRP operations.

The canonical implementation of these constraints is:

`backend/domain_constraints.py`

The values defined here are **synthetic prototype assumptions** unless explicitly stated otherwise. They must not be interpreted as Baghewala Field operating limits.

---

## 2. Controllable Operating Parameters

### CSS Parameters

| Parameter | Unit | Prototype Range | Definition |
|---|---|---:|---|
| Steam rate | t/h | 5.0–30.0 | Steam injection rate |
| Steam temperature | °C | 200–300 | Temperature of injected steam |
| Injection pressure | MPa | 1–10 | Steam injection pressure |
| Injection duration | h | 2–12 | Duration of steam injection |
| Soak duration | h | 6–72 | Period after injection before production |

### SRP Parameters

| Parameter | Unit | Prototype Range | Definition |
|---|---|---:|---|
| SPM | strokes/min | 2–10 | Pumping strokes per minute |
| Stroke length | m | 1–3 | Length of one pumping stroke |
| Pump load | % | 0–85 | Prototype surface pump/drive load indicator |

> **Important:** `pump_load_pct` is treated as a pump-load indicator in the prototype. It should not be interpreted as polished-rod/rod load unless the model explicitly defines it that way.

---

## 3. CSS Operating Workflow

The CSS process is represented using three phases:

### 3.1 Injection

Steam is injected into the well to increase the thermal condition of the heavy-oil system.

Relevant parameters:
- Steam rate
- Steam temperature
- Injection pressure
- Injection duration

### 3.2 Soak

After steam injection, the well enters a soak period to allow the injected heat to interact with the reservoir/oil system.

Relevant parameter:
- Soak duration

### 3.3 Production

After the soak period, the well returns to production. SRP operating parameters become relevant during the production phase.

The prototype therefore represents the simplified workflow:

**Injection → Soak → Production**

---

## 4. SRP Operating Workflow

SRP operation is represented through:

- SPM
- Stroke length
- Pump load

These parameters are used by the prototype to represent and optimize pumping operation during the production phase.

Actual SRP operation may depend on well inflow behavior and other well/equipment conditions. The prototype does not claim that a single operating pattern applies to every Baghewala well.

---

## 5. Temperature–Pressure Consistency

Steam temperature and pressure cannot be treated as completely independent when modeling saturated steam.

The prototype therefore includes a simplified saturation-pressure correlation in:

`backend/domain_constraints.py`

The correlation is used as a **prototype consistency check**, not as a steam-table replacement.

The prototype currently allows a maximum deviation of:

**35% from the estimated saturation pressure.**

A CSS temperature-pressure combination outside this tolerance is rejected by the validation function.

### Important limitation

The current correlation and tolerance are simplified modeling assumptions for the prototype. They are not verified Baghewala Field operating limits or equipment safety limits.

---

## 6. Validation Rules

The domain validation layer currently checks:

### CSS

- Steam rate is within the defined prototype range.
- Steam temperature is within the defined prototype range.
- Injection pressure is within the defined prototype range.
- Temperature-pressure consistency is checked.
- Injection duration is within the defined prototype range.
- Soak duration is within the defined prototype range.

### SRP

- SPM is within the defined prototype range.
- Stroke length is within the defined prototype range.
- Pump load is within the defined prototype range.

### Operating Phase

The prototype recognizes:

- `INJECTION`
- `SOAK`
- `PRODUCTION`

No additional phase-specific operating limits are claimed unless supported by field or equipment data.

---

## 7. Optimization Objectives

The Digital Twin prototype is intended to evaluate operating settings against the following objectives:

1. Increase oil production.
2. Improve steam efficiency / reduce unnecessary steam usage.
3. Reduce energy consumption.
4. Maintain acceptable SRP/pump performance.
5. Keep recommended operating settings within defined constraints.

The optimization output is model-derived and should not be interpreted as a field operating instruction without validation against actual well and equipment data.

---

## 8. Model Outputs

The domain inputs can be used to derive or predict:

- Oil production rate
- Energy consumption
- Steam-oil ratio (SOR) / steam efficiency
- Pump performance
- Production prediction
- Efficiency metrics
- Risk or constraint status

These outputs are model/prototype outputs unless supported by measured field data.

---

## 9. Data Classification

### Field Context

The following Baghewala context is treated as factual background based on available project research:

- Baghewala is a heavy-oil field.
- The field uses thermal recovery approaches including CSS.
- SRP is used for production in the field.

### Synthetic Prototype Data

The following must be treated as synthetic unless replaced by verified field data:

- Parameter operating ranges in `backend/domain_constraints.py`
- Prototype well IDs and coordinates where applicable
- Example well measurements
- Example production values
- Example pump/load values
- Example optimization thresholds
- Prototype safety/consistency tolerances

### Important

Synthetic prototype values must not be presented in the PPT, demo, API, or documentation as actual Baghewala operating limits or measured well data.

---

## 10. Domain Assumptions

The prototype currently assumes:

1. CSS operation can be represented through injection, soak, and production phases.
2. Steam rate, temperature, pressure, injection duration, and soak duration are the primary CSS controls.
3. SPM, stroke length, and pump load are the primary SRP controls.
4. Temperature-pressure consistency should be checked when representing saturated steam.
5. Production and efficiency predictions are model-derived.
6. Operating bounds are prototype modeling bounds and are not field-certified limits.
7. Actual operating limits must be replaced or refined when verified field, equipment, or operating data become available.

---

## 11. Source of Truth

`backend/domain_constraints.py` is the **single source of truth** for the numerical units, bounds, valid phases, and validation functions used by the prototype.

Other modules should import these constraints rather than independently hardcoding operating ranges.

This prevents different parts of the Digital Twin from using inconsistent domain rules.