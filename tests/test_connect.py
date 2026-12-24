from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from backend.app import today
from test_api import client_for, HEADERS, PASSWORD, PAYLOAD


def test_connect(tmp_path):
    path = tmp_path / "tasks.db"
    with client_for(path) as c:
        c.post("/api/login", headers=HEADERS, json={"password": PASSWORD})
        assert c.get("/api/schema").status_code == 200
        def grant(scopes):
            result = c.post("/api/agents", headers=HEADERS, json={"name":"hermes", "scopes":scopes}).json()
            return result["id"], {"Authorization":"Bearer "+result["token"]}
        uid, headers = grant(["read","write","plan"])
        _, reader = grant(["read"])
        c.cookies.clear()

        def post(tool, data, key="one", auth=headers):
            return c.post("/api/v1/"+tool, headers={**auth,"Idempotency-Key":key}, json=data)

        payload = {"tasks":[dict(PAYLOAD, fixed=True, target=150, unit="词")]}
        assert post("create_tasks",payload,auth=reader).status_code == 403
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda _: post("create_tasks",payload).json(),range(3)))
        assert results[0] == results[1] == results[2]
        task = results[0][0]
        assert post("create_tasks",{"tasks":[PAYLOAD]}).status_code == 409
        ref = {"id":task["id"],"version":1}
        progress = post("record_task_progress",dict(ref,actual=120),"progress").json()
        assert progress["actual"] == 120 and progress["status"] == "doing"
        assert post("complete_task",dict(ref,confirmed=True),"stale").status_code == 409
        assert post("complete_task",dict(ref,version=2,confirmed=True),"done").json()["status"] == "done"
        rule = post("create_recurring_task",dict(task=dict(PAYLOAD,scheduled_for=str(today()-timedelta(days=2))),frequency="daily"),"rule").json()
        assert len(c.get("/api/v1/get_tasks",headers=headers).json()) == 4
        assert post("update_recurring_task",dict(id=rule["id"],version=1,task=PAYLOAD,frequency="daily",paused=True),"pause").status_code == 200
        assert len(c.get("/api/v1/get_tasks",headers=headers).json()) == 4
        assert c.get("/api/tasks",headers=headers).status_code == 401
        c.post("/api/login", headers=HEADERS, json={"password": PASSWORD})
        assert c.get("/api/tasks/"+task["id"]+"/events").json()[0]["actor"] == "hermes"
        assert c.post("/api/agents/"+uid+"/revoke",headers=HEADERS).status_code == 200
        assert c.get("/api/v1/get_tasks",headers=headers).status_code == 401
    with client_for(path) as c:
        assert len(c.get("/api/v1/get_tasks",headers=reader).json()) == 4
