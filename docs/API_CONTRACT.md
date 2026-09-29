# SIH26120 API Contract — Version 1.0

Base URL during local development: `http://127.0.0.1:8000`

All well and model values are synthetic prototype assumptions for the SIH demo. They are not measured Baghewala operating data.

## `GET /health`

Checks whether the backend is running.

Response:

```json
{
  "status": "ok",
  "service": "sih26120-backend"
}
```

## `GET /well/{well_id}`

Returns the complete well state required by the Digital Twin.

Available demo well IDs:

- `BGW-07`
- `BGW-12`
- `BGW-21`

Example:

```text
GET /well/BGW-07
```

## `POST /simulate`

Runs one prediction using the selected well and parameter overrides.

### SRP request

```json
{
  "well_id": "BGW-07",
  "operation_type": "SRP",
  "parameters": {
    "spm": 6,
    "stroke_length_m": 2.2
  }
}
```

### CSS request

```json
{
  "well_id": "BGW-07",
  "operation_type": "CSS",
  "parameters": {
    "steam_rate_tph": 18,
    "steam_temperature_C": 240,
    "injection_pressure_MPa": 3.5,
    "injection_duration_hr": 8,
    "soak_duration_hr": 48
  }
}
```

If `parameters` is empty, the backend uses the selected well's baseline values.

Response includes:

- `well_id`
- `operation_type`
- `parameters_used`
- `prediction`
- `units`
- `data_notice`

## `POST /optimize`

Runs the Digital Twin optimizer and returns recommended settings.

### SRP request

```json
{
  "well_id": "BGW-07",
  "operation_type": "SRP",
  "objective": "net_value"
}
```

### CSS request

```json
{
  "well_id": "BGW-07",
  "operation_type": "CSS",
  "objective": "min_sor"
}
```

CSS objectives: `net_value` or `min_sor`.

Do **not** send a `constraints` field. The optimizer automatically uses Avika's shared `domain_constraints.py` bounds.

Response includes:

- `well_id`
- `operation_type`
- `objective_used`
- `optimization`
- `recommendation`
- `units`
- `data_notice`

## Errors

- `400` — invalid or unsafe parameter values
- `404` — well ID not found
- `422` — malformed request body
- `500` — unexpected backend error

## Units

The API returns units in every simulation and optimization response. Production is currently reported by the model in `bopd`; all values remain synthetic prototype outputs.