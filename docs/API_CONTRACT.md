# API Contract — Draft 0.1

The endpoints below are the integration boundary for the frontend. Do not change a shared request or response field without informing Ashwin and Kaushiki.

Base URL during local development: `http://127.0.0.1:8000`

## `GET /health`

Returns whether the backend is running.

```json
{
  "status": "ok",
  "service": "sih26120-backend"
}
```

## `GET /well/{well_id}`

Returns Mansi's well metadata, location, and baseline operating values.

The exact response fields remain pending until the GIS/well metadata schema is received.

## `POST /simulate`

Runs Anoop's prediction/digital-twin calculation for one well.

Initial request envelope:

```json
{
  "well_id": "string",
  "operation_type": "CSS or SRP",
  "parameters": {}
}
```

Initial response envelope:

```json
{
  "well_id": "string",
  "operation_type": "CSS or SRP",
  "prediction": {},
  "units": {},
  "warnings": []
}
```

`parameters`, `prediction`, and `units` must be finalized with Anoop and Avika.

## `POST /optimize`

Runs the optimization logic using an agreed target and operating constraints.

Initial request envelope:

```json
{
  "well_id": "string",
  "operation_type": "CSS or SRP",
  "target": "string",
  "constraints": {},
  "parameters": {}
}
```

Initial response envelope:

```json
{
  "well_id": "string",
  "recommendation": {},
  "expected_impact": {},
  "units": {},
  "warnings": []
}
```

## Error format

Use this response shape for API errors once the routes are implemented:

```json
{
  "detail": "Human-readable explanation"
}
```

Status codes: `400` for invalid submitted values, `404` for an unknown well ID, and `500` only for unexpected server failures.

