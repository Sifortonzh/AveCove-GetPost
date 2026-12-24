import hashlib
import json
import secrets
import time
from datetime import date, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request, Depends
from pydantic import BaseModel, Field, ValidationError

from .auth import token_hash
from .db import transaction


class Grant(BaseModel):
    name: Literal["hermes", "codex"]
    scopes: list[Literal["read", "write", "plan", "notes"]] = Field(default=["read"], min_length=1)
    days: int = Field(90, ge=1, le=365)


def issue(db, grant):
    raw = "gp_" + secrets.token_urlsafe(36)
    uid = str(uuid4())
    db.execute("INSERT INTO agents VALUES (?,?,?,?,?,NULL,NULL)", (
        uid, grant.name, token_hash(raw), json.dumps(grant.scopes), int(time.time()) + 86400 * grant.days))
    return {"id": uid, "token": raw}


def check(condition, detail, status=422):
    if not condition:
        raise HTTPException(status, detail)


def register(app, path, session, csrf, fields, change, get, event, now, today):
    class Task(fields):
        fixed: bool = False
        target: int = Field(0, ge=0, le=1000000)
        unit: str = Field("", max_length=20)

    class Rule(BaseModel):
        task: Task
        frequency: Literal["daily", "weekly", "monthly", "interval"]
        days: list[int] = Field(default=[], max_length=31)
        interval: int = Field(1, ge=1, le=365)
        end: date | None = None
        paused: bool = False
        policy: Literal["record","carry","ai"] = "record"

    def insert(db, task, actor, rule=None):
        stamp = now()
        task.update(id=str(uuid4()), created_at=stamp, updated_at=stamp, origin=actor,
                    completed_at=stamp if task["status"] == "done" else None,
                    rule_id=rule, occurrence=task["scheduled_for"] if rule else None)
        if task["status"] == "done":
            task["actual"] = task["target"]
        db.execute(f"INSERT INTO tasks ({','.join(task)}) VALUES ({','.join('?' for _ in task)})",
                   tuple(task.values()))
        row = get(db, task["id"])
        event(db, "create", None, row, actor)
        return row

    def generate(db):
        day = today()
        for row in db.execute("SELECT * FROM rules WHERE cursor<=?", (day.isoformat(),)).fetchall():
            rule = Rule.model_validate_json(row["spec"])
            start = rule.task.scheduled_for
            d = date.fromisoformat(row["cursor"])
            while d <= day and (not rule.end or d <= rule.end):
                matches = {"daily": True, "weekly": d.isoweekday() in rule.days,
                           "monthly": d.day in rule.days, "interval": (d-start).days % rule.interval == 0}
                if not rule.paused and matches[rule.frequency]:
                    task = dict(rule.task.model_dump(mode="json"), scheduled_for=d.isoformat())
                    prev = db.execute("SELECT * FROM tasks WHERE rule_id=? ORDER BY occurrence DESC LIMIT 1",
                                      (row["id"],)).fetchone()
                    if prev and not prev["deleted_at"] and not prev["skipped"] and prev["status"] != "done":
                        if rule.policy == "carry" and prev["unit"] == task["unit"]:
                            task["target"] += max(0, prev["target"]-prev["actual"])
                        if rule.policy == "ai":
                            db.execute("UPDATE tasks SET needs_review=1 WHERE id=?", (prev["id"],))
                    insert(db, task, "system", row["id"])
                d += timedelta(days=1)
            db.execute("UPDATE rules SET cursor=? WHERE id=?", (d.isoformat(), row["id"]))

    def sync():
        with transaction(path, write=True) as db:
            generate(db)

    @app.get("/api/agents", dependencies=[Depends(session)])
    def agents():
        with transaction(path) as db:
            return [dict(row, scopes=json.loads(row["scopes"])) for row in db.execute(
                "SELECT id,name,scopes,expires,used,revoked FROM agents")]

    @app.post("/api/agents", dependencies=[Depends(session), Depends(csrf)])
    def create(grant: Grant):
        with transaction(path, write=True) as db:
            return issue(db, grant)

    @app.post("/api/agents/{uid}/{action}", dependencies=[Depends(session), Depends(csrf)])
    def revoke(uid: str, action: Literal["rotate", "revoke"]):
        with transaction(path, write=True) as db:
            row = db.execute("SELECT * FROM agents WHERE id=? AND revoked IS NULL", (uid,)).fetchone()
            check(row, "授权不存在", 404)
            db.execute("UPDATE agents SET revoked=? WHERE id=?", (int(time.time()), uid))
            if action == "rotate":
                return issue(db, Grant(name=row["name"], scopes=json.loads(row["scopes"])))
            return {"revoked": True}

    def identity(request):
        if "authorization" not in request.headers:
            session(request)
            if request.method != "GET":
                csrf(request)
            return "user"
        scheme, _, raw = request.headers["authorization"].partition(" ")
        check(scheme.lower() == "bearer" and raw.startswith("gp_"), "无效授权", 401)
        return token_hash(raw)

    def authorize(db, principal, scope):
        if principal == "user":
            return "user", "manual"
        stamp = int(time.time())
        row = db.execute("SELECT * FROM agents WHERE digest=? AND revoked IS NULL AND expires>?",
                         (principal, stamp)).fetchone()
        check(row, "授权已失效", 401)
        check(scope in json.loads(row["scopes"]), "权限不足", 403)
        db.execute("UPDATE agents SET used=? WHERE id=?", (stamp, row["id"]))
        return row["id"], row["name"]

    @app.get("/api/v1/{tool}")
    def query(tool: str, request: Request, subject: str | None = None, status: str | None = None,
              priority: str | None = None, start: date | None = None, end: date | None = None):
        principal = identity(request)
        with transaction(path, write=True) as db:
            authorize(db, principal, "read")
            generate(db)
            if tool == "get_recurring_tasks":
                return [dict(r, spec=json.loads(r["spec"])) for r in db.execute("SELECT * FROM rules")]
            check(tool in ("get_tasks", "get_plan", "get_progress", "today"), "未知工具", 404)
            if tool == "today":
                start = end = today()
            sql = "SELECT * FROM tasks WHERE deleted_at IS NULL AND skipped=0"
            args = []
            for clause, value in (("subject_code=?", subject), ("priority=?", priority),
                                  ("status=?", status), ("scheduled_for>=?", start), ("scheduled_for<=?", end)):
                if value is not None:
                    sql += " AND " + clause
                    args.append(str(value))
            rows = [dict(r) for r in db.execute(sql + " ORDER BY scheduled_for,priority", args)]
            if tool == "get_progress":
                return summary(rows)
            return rows

    def summary(rows):
        done = [r for r in rows if r["status"] == "done"]
        cycles = [r for r in rows if r["rule_id"]]
        successful = {r["scheduled_for"] for r in cycles if r["status"] == "done"}
        streak = 0
        day = today()
        if str(day) not in successful:
            day -= timedelta(days=1)
        while str(day) in successful:
            streak += 1
            day -= timedelta(days=1)
        return dict(streak_days=streak, cycles=len(cycles),
                    cycle_rate=sum(r["status"] == "done" for r in cycles)/len(cycles) if cycles else None,
                    total=len(rows), done=len(done), actual=sum(r["actual"] for r in rows),
                    minutes=sum(r["minutes"] for r in rows),
                    planned=sum(r["estimated_minutes"] for r in rows),
                    missed=sum(r["scheduled_for"] < str(today()) and r["status"] != "done" for r in rows))

    def execute(db, tool, data, actor):
        if tool == "create_tasks":
            items = data.get("tasks")
            check(isinstance(items, list) and 1 <= len(items) <= 100, "一次提交 1–100 项")
            tasks = [Task.model_validate(item) for item in items]
            check(all(t.status != "done" for t in tasks), "新增时不能代为完成")
            rows = [insert(db, t.model_dump(mode="json"), actor) for t in tasks]
            if data.get("inbox_id"):
                check(db.execute("UPDATE inbox SET task_id=? WHERE id=? AND task_id IS NULL",
                                 (rows[0]["id"],data["inbox_id"])).rowcount,"收件箱记录不存在或已处理",409)
            return rows
        if tool in ("create_recurring_task", "update_recurring_task"):
            rule = Rule.model_validate(data)
            check(rule.task.status == "todo" and not rule.task.fixed, "循环模板须为普通待办")
            start = rule.task.scheduled_for
            check((today()-start).days <= 3660 and (not rule.end or rule.end >= start), "日期范围无效")
            if rule.frequency in ("monthly", "weekly"):
                limit = 7 if rule.frequency == "weekly" else 31
                check(rule.days and all(1 <= n <= limit for n in rule.days), "请指定周期日期")
            if tool == "create_recurring_task":
                uid = str(uuid4())
                db.execute("INSERT INTO rules(id,spec,cursor) VALUES (?,?,?)",
                           (uid, rule.model_dump_json(), str(start)))
            else:
                uid = data.get("id")
                check(db.execute("UPDATE rules SET spec=?,version=version+1,cursor=max(cursor,?) WHERE id=? AND version=?",
                                 (rule.model_dump_json(), str(start), uid, data.get("version"))).rowcount,
                      "规则已变化，请刷新", 409)
            generate(db)
            return dict(db.execute("SELECT * FROM rules WHERE id=?", (uid,)).fetchone())
        uid = data.get("id")
        check(isinstance(uid, str), "缺少任务 ID")
        before = get(db, uid)
        version = data.get("version")
        check(type(version) is int and version == before["version"], "版本冲突，请刷新", 409)
        check(not before["skipped"], "实例已跳过", 409)
        if tool == "defer_task":
            day = date.fromisoformat(data["scheduled_for"])
            check(str(day) > max(str(today()), before["scheduled_for"]) and before["status"] != "done", "延期日期无效")
            changes = dict(scheduled_for=str(day), postpone_count=before["postpone_count"]+1, status="todo")
        elif tool == "complete_task":
            check(data.get("confirmed") is True, "须有用户完成反馈")
            check(before["status"] != "done", "任务已完成", 409)
            changes = dict(status="done", completed_at=now(), actual=before["target"] or before["actual"])
        elif tool == "record_task_progress":
            actual = int(data["actual"])
            minutes = int(data.get("minutes", before["minutes"]))
            check(0 <= actual <= 1000000 and 0 <= minutes <= 1440 and before["status"] != "done", "进度无效")
            changes = dict(actual=actual, minutes=minutes, status="doing")
        elif tool == "skip_task":
            check(before["rule_id"] and before["status"] != "done", "只能跳过未完成的循环实例")
            changes = dict(skipped=1)
        else:
            check(tool == "update_task", "未知工具", 404)
            patch = data["changes"]
            check(isinstance(patch, dict) and patch and set(patch) <= set(Task.model_fields), "字段无效")
            check(patch.get("status") != "done", "请使用完成工具")
            values = Task.model_validate({**before, **patch}).model_dump(mode="json")
            changes = {key: values[key] for key in patch}
            if "status" in patch:
                changes["completed_at"] = None
        return change(db, uid, version, changes, tool, actor)

    @app.post("/api/v1/{tool}")
    def run(tool: str, data: dict, request: Request):
        principal = identity(request)
        key = request.headers.get("Idempotency-Key", "")
        check(1 <= len(key) <= 128, "需要 Idempotency-Key")
        reason = data.get("reason", "")
        check(isinstance(reason, str) and len(reason) <= 500, "原因过长")
        digest = hashlib.sha256(json.dumps([tool, data], sort_keys=True).encode()).hexdigest()
        with transaction(path, write=True) as db:
            agent, actor = authorize(db, principal, "plan" if "recurring" in tool else "write")
            old = db.execute("SELECT * FROM receipts WHERE agent=? AND key=?", (agent, key)).fetchone()
            if old:
                check(old["fingerprint"] == digest, "幂等键已用于不同请求", 409)
                return json.loads(old["result"])
            try:
                result = execute(db, tool, data, actor)
            except (ValueError, KeyError, TypeError, OverflowError, ValidationError):
                raise HTTPException(422, "请检查字段、类型及日期")
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?)",
                       (agent, key, digest, tool, reason, json.dumps(result), now()))
            return result

    from .memory import mount
    mount(app, path, identity, authorize, now, insert, Task, summary)
    return sync
