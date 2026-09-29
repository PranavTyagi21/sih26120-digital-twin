from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_nonexistent_well_simulation():
    response = client.post(
        "/simulate",
        json={
            "well_id": "DOES-NOT-EXIST",
            "operation_type": "SRP",
            "parameters": {
                "spm": 6,
                "stroke_length_m": 2.2,
            },
        },
    )

    assert response.status_code == 404


def test_invalid_optimization_objective():
    response = client.post(
        "/optimize",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "objective": "invalid_objective",
        },
    )

    assert response.status_code == 422

def test_invalid_srp_parameters():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "SRP",
            "parameters": {
                "spm": 100,
                "stroke_length_m": 2.2,
            },
        },
    )

    assert response.status_code in [400, 422]

def test_css_steam_rate_out_of_range():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "parameters": {
                "steam_rate_tph": 40,
            },
        },
    )

    assert response.status_code == 400


def test_css_temperature_out_of_range():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "parameters": {
                "steam_temperature_C": 350,
            },
        },
    )

    assert response.status_code == 400


def test_css_invalid_temperature_pressure_pair():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "parameters": {
                "steam_temperature_C": 250,
                "injection_pressure_MPa": 1.2,
            },
        },
    )

    assert response.status_code == 400