# SIH26120 — Digital Twin for Heavy Oil Well Optimization

Backend workspace for the Baghewala Field CSS and SRP optimization demo.

## Scope

The backend connects the frontend with the digital twin, prediction logic, and optimization logic. It intentionally excludes authentication, cloud deployment, and microservices for the initial demo.

## Structure

- `backend/` — FastAPI service and local runtime data.
- `docs/` — API contract and teammate integration notes.
- `tests/` — Backend tests.

## Run locally

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Check the service at `http://127.0.0.1:8000/health`.

## Before implementation

Confirm the parameter names, units, and validation ranges with Anoop and Avika before implementing the simulation and optimization routes. See `docs/API_CONTRACT.md`.

