from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_srp_optimization():
    response = client.post(
        "/optimize",
        json={
            "well_id": "BGW-07",
            "operation_type": "SRP",
            "objective": "net_value",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["well_id"] == "BGW-07"
    assert data["operation_type"] == "SRP"
    assert "recommendation" in data


def test_css_optimization():
    response = client.post(
        "/optimize",
        json={
            "well_id": "BGW-07",
            "operation_type": "CSS",
            "objective": "min_sor",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["well_id"] == "BGW-07"
    assert data["operation_type"] == "CSS"
    assert "recommendation" in data