from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_srp_simulation():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "SRP",
            "parameters": {
                "spm": 6,
                "stroke_length_m": 2.2,
            },
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["well_id"] == "BGW-07"
    assert data["operation_type"] == "SRP"
    assert "prediction" in data


def test_css_simulation():
    response = client.post(
        "/simulate",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "parameters": {
                "steam_rate_tph": 18,
                "steam_temperature_C": 240,
                "injection_pressure_MPa": 3.5,
                "injection_duration_hr": 8,
                "soak_duration_hr": 48,
            },
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["well_id"] == "BGW-07"
    assert data["operation_type"] == "CSS"
    assert "prediction" in data