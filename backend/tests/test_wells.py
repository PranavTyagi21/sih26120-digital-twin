from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_get_all_wells():
    response = client.get("/wells")

    assert response.status_code == 200

    data = response.json()

    assert "wells" in data
    assert len(data["wells"]) == 3

    well_ids = {well["well_id"] for well in data["wells"]}

    assert well_ids == {"BGW-07", "BGW-12", "BGW-21"}


def test_wells_include_gis_metadata():
    response = client.get("/wells")

    assert response.status_code == 200

    for well in response.json()["wells"]:
        assert "latitude" in well
        assert "longitude" in well
        assert "status" in well
        assert well["data_source"] == "synthetic"
        assert well["coordinate_type"] == "synthetic"