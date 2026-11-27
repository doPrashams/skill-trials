from fastapi.testclient import TestClient

from trials.ui import app

client = TestClient(app)


def test_promote_refuses_main_without_the_recorded_step() -> None:
    response = client.post("/api/promote/migrate_skill_version", json={"phrase": "ship v2"})
    assert response.status_code == 409


def test_index_loads() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Skill Trials" in response.text
