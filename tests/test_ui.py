from fastapi.testclient import TestClient

from trials.ui import app

client = TestClient(app)


def test_promote_wrong_phrase_is_refused() -> None:
    response = client.post("/api/promote/migrate_skill_version", json={"phrase": "nope"})
    assert response.status_code == 409


def test_index_loads() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Skill Trials" in response.text
    assert "off-switch" in response.text
    assert "transcript" in response.text
