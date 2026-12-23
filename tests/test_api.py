from datetime import timedelta
from fastapi.testclient import TestClient
from backend.app import create_app, today, TARGET
from backend.auth import hash_password
from backend.db import transaction

ORIGIN = "https://gopost.test"
HEADERS = {"Origin": ORIGIN, "X-GoPost-Request": "1"}
PASSWORD = "test-only-password"
PAYLOAD = {"title": "生理练习", "subject_code": "306", "estimated_minutes": 60}


def client_for(path):
    return TestClient(create_app(db_path=path, password_hash=hash_password(PASSWORD), secure_cookie=True, origin=ORIGIN), base_url=ORIGIN)


def test_public_and_auth(tmp_path):
    with client_for(tmp_path / "test.sqlite") as client:
        assert client.get("/api/health").json()["status"] == "ok"
        assert client.get("/api/config/public").json()["target"] == TARGET
        assert len(client.get("/api/subjects").json()) == 3
        for url in ("/api/tasks", "/api/exports/tasks.md", "/api/tasks/x/events"):
            assert client.get(url).status_code == 401
        assert client.post("/api/tasks", json=PAYLOAD, headers=HEADERS).status_code == 401
        assert client.post("/api/login", json={"password": PASSWORD}).status_code == 403
        assert client.post("/api/login", json={"password": "wrong"}, headers=HEADERS).status_code == 401
        response = client.post("/api/login", json={"password": PASSWORD}, headers=HEADERS)
        assert response.status_code == 200
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "Secure" in response.headers["set-cookie"]
        assert client.post("/api/tasks", json=PAYLOAD).status_code == 403
        assert client.post("/api/logout", headers=HEADERS).status_code == 200
        assert client.get("/api/tasks").status_code == 401


def test_lifecycle_and_restart(tmp_path):
    db_path = tmp_path / "test.sqlite"
    with client_for(db_path) as client:
        client.post("/api/login", json={"password": PASSWORD}, headers=HEADERS)
        task = client.post("/api/tasks", json=PAYLOAD, headers=HEADERS).json()
        assert task["status"] == "todo" and task["version"] == 1
        task_id = task["id"]
        endpoint = f"/api/tasks/{task_id}"
        assert client.get("/api/tasks?subject=306").json()[0]["id"] == task_id
        assert client.get("/api/tasks?subject=201").json() == []
        assert client.get("/api/tasks?date=" + today().isoformat()).json()[0]["id"] == task_id
        update = {**task, "status": "done", "title": "生理练习复盘"}
        completed = client.patch(endpoint, json=update, headers=HEADERS).json()
        assert completed["completed_at"] and completed["version"] == 2
        assert client.patch(endpoint, json=update, headers=HEADERS).status_code == 409
        assert "[x] 生理练习复盘" in client.get("/api/exports/tasks.md").text
        reopened = client.patch(endpoint, json={**completed, "status": "todo"}, headers=HEADERS).json()
        assert reopened["completed_at"] is None
        postponed = client.post(endpoint + "/postpone", headers=HEADERS, json={
            "version": reopened["version"], "scheduled_for": (today() + timedelta(days=1)).isoformat()
        }).json()
        assert postponed["postpone_count"] == 1
    with client_for(db_path) as client:
        client.post("/api/login", json={"password": PASSWORD}, headers=HEADERS)
        assert client.get("/api/tasks").json()[0]["id"] == task_id
        response = client.request("DELETE", endpoint, headers=HEADERS, json={"version": postponed["version"]})
        assert response.status_code == 200
        assert client.get("/api/tasks").json() == []
        assert "[x]" not in client.get("/api/exports/tasks.md").text
        assert [event["action"] for event in client.get(endpoint + "/events").json()] == ["create", "complete", "update", "postpone", "delete"]
    with transaction(db_path) as db:
        assert db.execute("SELECT deleted_at FROM tasks WHERE id=?", (task_id,)).fetchone()[0]
