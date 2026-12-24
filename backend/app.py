import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .auth import token_hash, verify_password
from .db import migrate, transaction

TARGET = "2027-12-18T08:30:00+08:00"
TZ = ZoneInfo("Asia/Shanghai")
SUBJECTS = [
    {"code": "306", "label": "西综", "name": "临床医学综合能力（西医）",
     "modules": ["生理学", "生物化学", "病理学", "内科学", "外科学", "医学人文"]},
    {"code": "201", "label": "英语一", "name": "英语一",
     "modules": ["阅读", "完形", "新题型", "翻译", "小作文", "大作文"]},
    {"code": "101", "label": "政治", "name": "思想政治理论",
     "modules": ["马克思主义基本原理", "毛中特", "史纲", "思修法基", "习近平新时代中国特色社会主义思想", "形势与政策"]},
]
Subject = Literal["101", "201", "306"]
Priority = Literal["P0", "P1", "P2", "P3"]
Status = Literal["todo", "doing", "done"]
COOKIE = "gopost_session"
SESSION_SECONDS = 28 * 86400


def now():
    return datetime.now(timezone.utc).isoformat()


def today():
    return datetime.now(TZ).date()


class Login(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class TaskFields(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description_md: str = Field(default="", max_length=20000)
    subject_code: Subject
    priority: Priority = "P2"
    estimated_minutes: int = Field(default=30, ge=0, le=1440)
    scheduled_for: date = Field(default_factory=today)
    status: Status = "todo"

    @field_validator("title")
    @classmethod
    def clean_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("请输入任务名称")
        return value


class TaskPatch(TaskFields):
    fixed: bool = False
    target: int = Field(0, ge=0, le=1000000)
    unit: str = Field("", max_length=20)
    version: int = Field(ge=1)


class Version(BaseModel):
    version: int = Field(ge=1)


class Postpone(Version):
    scheduled_for: date


def create_app(db_path=None, password_hash=None, secure_cookie=None, origin=None, frontend=None):
    path = Path(db_path or os.environ.get("GOPOST_DB", "data/gopost.sqlite3"))
    password_hash = password_hash or os.environ.get("GOPOST_PASSWORD_HASH", "")
    secure_cookie = secure_cookie if secure_cookie is not None else os.environ.get("GOPOST_SECURE_COOKIE", "1") == "1"
    origin = origin or os.environ.get("GOPOST_ORIGIN", "https://gopost.avecove.com")
    frontend = Path(frontend or os.environ.get("GOPOST_FRONTEND", Path(__file__).resolve().parents[1] / "frontend/dist"))
    login_failures = []
    login_lock = Lock()

    @asynccontextmanager
    async def lifespan(app):
        if not password_hash:
            raise RuntimeError("GOPOST_PASSWORD_HASH is required")
        migrate(path)
        sync()
        yield

    app = FastAPI(title="AveCove GoPost", version="0.0.2", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    def csrf(request: Request):
        if request.headers.get("origin") != origin or request.headers.get("x-gopost-request") != "1":
            raise HTTPException(403, "请求来源无效")

    def require_session(request: Request):
        token = request.cookies.get(COOKIE)
        if not token:
            raise HTTPException(401, "请先登录")
        with transaction(path) as db:
            session = db.execute(
                "SELECT 1 FROM sessions WHERE token_hash=? AND expires_at>?",
                (token_hash(token), int(time.time())),
            ).fetchone()
        if not session:
            raise HTTPException(401, "请先登录")
        return token

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/health")
    def health():
        with transaction(path) as db:
            db.execute("SELECT 1").fetchone()
        return {"status": "ok", "version": "0.0.2"}

    @app.get("/api/config/public")
    def config():
        return {"brand": "AveCove GoPost", "timezone": "Asia/Shanghai", "target": TARGET}

    @app.get("/api/subjects")
    def subjects():
        return SUBJECTS

    @app.get("/api/session")
    def session(request: Request):
        try:
            require_session(request)
            return {"authenticated": True}
        except HTTPException:
            return {"authenticated": False}

    @app.post("/api/login", dependencies=[Depends(csrf)])
    def login(payload: Login, response: Response):
        with login_lock:
            cutoff = time.monotonic() - 60
            login_failures[:] = [stamp for stamp in login_failures if stamp > cutoff]
            if len(login_failures) >= 8:
                raise HTTPException(429, "尝试次数过多，请稍后再试")
            if not verify_password(payload.password, password_hash):
                login_failures.append(time.monotonic())
                raise HTTPException(401, "密码错误")
            login_failures.clear()
        token = secrets.token_urlsafe(32)
        expiry = int(time.time()) + SESSION_SECONDS
        with transaction(path, write=True) as db:
            db.execute("DELETE FROM sessions WHERE expires_at<=?", (int(time.time()),))
            db.execute("INSERT INTO sessions VALUES (?,?)", (token_hash(token), expiry))
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=secure_cookie, samesite="strict", path="/")
        return {"authenticated": True}

    @app.post("/api/logout", dependencies=[Depends(csrf)])
    def logout(response: Response, token=Depends(require_session)):
        with transaction(path, write=True) as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(token),))
        response.delete_cookie(COOKIE, secure=secure_cookie, httponly=True, samesite="strict")
        return {"authenticated": False}

    def get_task(db, task_id):
        row = db.execute("SELECT * FROM tasks WHERE id=? AND deleted_at IS NULL", (task_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "任务不存在")
        return dict(row)

    def event(db, action, before, after, actor="user"):
        db.execute("INSERT INTO task_events VALUES (?,?,?,?,?,?,?)", (
            str(uuid4()), after["id"], actor, action,
            json.dumps(before, ensure_ascii=False) if before else None,
            json.dumps(after, ensure_ascii=False), now(),
        ))

    def change(db, task_id, version, changes, action, actor="user"):
        before = get_task(db, task_id)
        if before["version"] != version:
            raise HTTPException(409, "任务已更新，请刷新后重试")
        changes.update(updated_at=now(), version=version + 1)
        sql = ", ".join(f"{key}=?" for key in changes)
        db.execute(f"UPDATE tasks SET {sql} WHERE id=?", (*changes.values(), task_id))
        after = dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())
        event(db, action, before, after, actor)
        return after

    from .connect import register
    sync = register(app, path, require_session, csrf, TaskFields, change, get_task, event, now, today)

    @app.get("/api/schema", dependencies=[Depends(require_session)])
    def schema():
        return app.openapi()

    def list_tasks(db, status=None, subject=None, scheduled=None):
        sync()
        sql = "SELECT * FROM tasks WHERE deleted_at IS NULL AND skipped=0"
        args = []
        for field, value in (("status", status), ("subject_code", subject), ("scheduled_for", scheduled)):
            if value is not None:
                sql += f" AND {field}=?"
                args.append(str(value))
        return [dict(row) for row in db.execute(sql + " ORDER BY scheduled_for, priority, created_at", args)]

    @app.get("/api/tasks", dependencies=[Depends(require_session)])
    def tasks(status: Status | None = None, subject: Subject | None = None, date: date | None = None):
        with transaction(path) as db:
            return list_tasks(db, status, subject, date)

    @app.post("/api/tasks", status_code=201, dependencies=[Depends(require_session), Depends(csrf)])
    def make_task(payload: TaskFields):
        task = payload.model_dump(mode="json")
        stamp = now()
        task.update(id=str(uuid4()), origin="manual", created_at=stamp, updated_at=stamp,
                    completed_at=stamp if task["status"] == "done" else None)
        with transaction(path, write=True) as db:
            db.execute(f"INSERT INTO tasks ({','.join(task)}) VALUES ({','.join('?' for _ in task)})", tuple(task.values()))
            after = get_task(db, task["id"])
            event(db, "create", None, after)
        return after

    @app.patch("/api/tasks/{task_id}", dependencies=[Depends(require_session), Depends(csrf)])
    def edit_task(task_id: str, payload: TaskPatch):
        changes = payload.model_dump(mode="json", exclude={"version"} | ({"fixed","target","unit"} - payload.model_fields_set))
        with transaction(path, write=True) as db:
            before = get_task(db, task_id)
            if payload.status == "done" and before["status"] != "done" and before["target"]:
                changes["actual"] = changes.get("target", before["target"])
            changes["completed_at"] = (before["completed_at"] or now()) if payload.status == "done" else None
            return change(db, task_id, payload.version, changes, "complete" if payload.status == "done" and before["status"] != "done" else "update")

    @app.post("/api/tasks/{task_id}/postpone", dependencies=[Depends(require_session), Depends(csrf)])
    def postpone(task_id: str, payload: Postpone):
        with transaction(path, write=True) as db:
            before = get_task(db, task_id)
            if payload.scheduled_for <= max(date.fromisoformat(before["scheduled_for"]), today()):
                raise HTTPException(422, "延期日期必须晚于原计划和今天")
            if before["status"] == "done":
                raise HTTPException(422, "已完成任务不能延期")
            return change(db, task_id, payload.version, {
                "scheduled_for": payload.scheduled_for.isoformat(), "status": "todo",
                "postpone_count": before["postpone_count"] + 1,
            }, "postpone")

    @app.delete("/api/tasks/{task_id}", dependencies=[Depends(require_session), Depends(csrf)])
    def delete_task(task_id: str, payload: Version):
        with transaction(path, write=True) as db:
            change(db, task_id, payload.version, {"deleted_at": now()}, "delete")
        return {"deleted": True}

    @app.get("/api/tasks/{task_id}/events", dependencies=[Depends(require_session)])
    def events(task_id: str):
        with transaction(path) as db:
            rows = db.execute("SELECT * FROM task_events WHERE task_id=? ORDER BY created_at", (task_id,)).fetchall()
            return [dict(row) for row in rows]

    @app.get("/api/exports/tasks.md", dependencies=[Depends(require_session)])
    def export(subject: Subject | None = None):
        with transaction(path) as db:
            rows = list_tasks(db, subject=subject)
        from .markdown import to_markdown
        return PlainTextResponse(to_markdown(rows), media_type="text/markdown",
                                 headers={"Content-Disposition": 'attachment; filename="gopost-tasks.md"'})

    if (frontend / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

    @app.get("/{route:path}")
    def spa(route: str):
        if route == "api" or route.startswith("api/"):
            raise HTTPException(404, "接口不存在")
        index = frontend / "index.html"
        if not index.is_file():
            raise HTTPException(404, "前端尚未构建")
        if route == "favicon.svg" and (frontend / route).is_file():
            return FileResponse(frontend / route)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
