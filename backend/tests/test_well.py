from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_get_existing_well():
    response = client.get("/well/BGW-07")

    assert response.status_code == 200

    data = response.json()

    assert data["well_id"] == "BGW-07"


def test_get_nonexistent_well():
    response = client.get("/well/DOES-NOT-EXIST")

    assert response.status_code == 404