# AveCove GoPost · 技术架构（建议）

## 目标与约束

目标环境：韩国服务器 `ten_m1`，预期 IP `43.133.66.178`；域名 `gopost.avecove.com`；部署方式为 **systemd + Caddy**，不使用 Docker 作为默认部署方式。**部署前由 Dev 会话实际核查服务器、DNS、端口、权限和已有服务；本文件不代表已连接/已上线。**

建议技术栈：前端 Vue 3 + TypeScript + Vite + Tailwind CSS；后端 Python FastAPI + Pydantic + SQLAlchemy/Alembic；数据 SQLite WAL（单机）并预留迁移接口。前后端同域反向代理，管理 API 默认不对未授权访问开放。前端可使用 Markdown 渲染器、编辑器及日历/拖拽库，但须先确认依赖可维护性。

## 模块架构

```text
Browser (desktop/mobile)
  ├─ War Room / Countdown
  ├─ Tasks (Kanban/List/Markdown/Calendar)
  ├─ Subjects / Planning
  └─ Notes / Analytics / Settings
            │ HTTPS
            ▼
        Caddy reverse proxy
            ▼
     GoPost REST API (FastAPI)
       ├─ Auth & permissions
       ├─ Plans / Tasks / Inbox
       ├─ Subjects / Knowledge
       ├─ Audit / Revisions
       ├─ Scheduling Engine
       ├─ Memos Sync Adapter
       └─ External Agent API / MCP
            │
      SQLite WAL / file storage
            ▲
      Hermes (Telegram), Codex, Memos
```

## 统一数据模型（第一版预留，可调整字段名）

- `users`: id, timezone, settings, created_at.
- `subjects`: code (101/201/306), label, metadata.
- `plans`: id, level (year/phase/month/week/day), subject_code?, start_at, end_at, status, parent_id, version.
- `tasks`: id UUID, title, description_md, subject_code?, chapter_id?, priority (P0-P3), status, origin (`manual|hermes|codex|scheduler|import`), estimated_minutes, actual_minutes, due_at, scheduled_for, completed_at, predecessor_ids, locked_by_user, postpone_count, version, created_at, updated_at, deleted_at.
- `task_events`: id, task_id, actor, action, before_json, after_json, reason, correlation_id, created_at. Changes auditable; revert via compensating event.
- `study_sessions`: task_id, duration_minutes, result_json, notes_md, created_at.
- `knowledge_nodes`: subject_code, parent_id, outline_code, name, mastery_state, next_review_at.
- `practice_attempts`: item_key, subject_code, paper_year, first_attempt, score, elapsed_seconds, error_type, created_at.
- `inbox_items`: id, source, raw_payload, parsed_task_id?, status.
- `external_links`: entity_kind, entity_id, provider, remote_id, remote_version, last_sync_at.
- `agent_tokens`: hashed token identifier, scope, revoked_at; do not store plaintext.
- `agent_actions`: actor, command, payload hash, idempotency_key, status, response, timestamp.
- `time_budgets`, `calendar_events`, `reports`: reserved for later implementation.

Tasks are the single source of truth. All views read/write the same task objects; Markdown export is a projection, not a competing database. If implementing bidirectional Markdown import, parse front matter with stable IDs and validation; never overwrite current revisions without conflict checks.

## REST API first slice (v0.0.1)

- `GET /api/health` (safe public status, no secrets)
- `GET /api/config/public` (brand, timezone, target countdown timestamp)
- `GET /api/subjects`
- `GET /api/tasks?status=&subject=&date=`
- `POST /api/tasks` (validated create)
- `PATCH /api/tasks/{id}` (If-Match/version)
- `GET /api/tasks/{id}/events`
- `GET /api/exports/tasks.md` (authorized)

Private endpoints use authenticated sessions or scoped tokens; configure CSRF/CORS properly. No unauthenticated administrative task writes. v0.0.1 may implement a minimum safe scope, but must not ship an open write API and call it temporary.

## Future integration contracts

- Hermes: authenticated tasks query, generate draft schedule, record feedback, Telegram notification; webhooks or polling to be selected after validating installed Hermes version.
- Codex: authenticated tool/API schema for read/create/update tasks and report generation; restrict tool permissions and actions requiring approval.
- Memos: read/search/create/update notes through version-verified API; GoPost stores memo ID, timestamps and sync conflict markers. Treat notes as belonging to Memos, not duplicated editable canonical content.
- Calendar: ICS import first; Google Calendar integration optional and permission-driven.
- MCP: introduce when REST model stable; tool permission boundaries mirror REST auth; read-only tools by default.

## Deployment & reliability

1. Read-only inspect: `ssh ten_m1`, OS, disk/RAM, Python/Node, network/firewall, Caddy config, existing sites, DNS, HTTPS.
2. Clone via correct GitHub credentials; create isolated app directory and least-privilege service user when practical.
3. Set `.env` or systemd credential file with restricted permissions; never commit it.
4. Create venv/build assets, migration, service unit, Caddy site block; validate Caddy before reload. Do not disrupt existing domains.
5. Implement SQLite backup + restore drill and rollback plan; persist DB outside repository and web root.
6. HTTPS, health probe, restart policy, resource limits, logging rotation, deploy smoke test.
7. Ensure public GitHub repository contains only source, docs, safe examples and mock data.

## Known unverified assumptions

- `ssh ten_m1` was confirmed working by the user **in a separate Codex local session**; this planning context has not verified the server independently.
- DNS/HTTPS for `gopost.avecove.com` have not been checked in this session.
- Hermes, Memos versions and auth contracts have not been inspected.
- Calendar rota, target school, study goals, actual grades and historical exam resources are not yet available; no invented values may be presented as facts.

## v0.0.1 实施口径

实际使用 Python 标准库 SQLite + 版本化 SQL migration，避免首版额外 ORM 依赖。
任务状态采用 todo / doing / done，延期更新 scheduled_for、postpone_count 并保留事件。
会话 token 仅存哈希；登录密码使用 PBKDF2-HMAC-SHA256 及独立随机盐，登录有短时限速。
写操作校验 Origin 和自定义请求头，Cookie 使用 HttpOnly、SameSite=Strict，生产开启 Secure。
PATCH / DELETE / postpone 请求通过 JSON version 做乐观并发校验；软删除保留审计历史。
新增 /api/login、/api/logout、/api/session、DELETE /api/tasks/{id}、
POST /api/tasks/{id}/postpone。后端直接托管前端构建结果并支持 SPA 内页刷新。
详见 [部署说明](deploy/README.md)。规划中的其他实体和 Agent 权限尚未实现。

## Connect / Memory
Session + CSRF and per-client Bearer grants converge on the SQLite task service.
Successful writes and receipts commit together under BEGIN IMMEDIATE. Recurrence
uses a Shanghai date cursor and unique per-rule occurrence. MCP stdio calls HTTPS.
Memory uses a separate remote adapter, local references and pending write markers.
No external service gets SQL access. See integrations/README.md.
