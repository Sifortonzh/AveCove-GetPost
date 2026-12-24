# AveCove GoPost

[简体中文](README-zh.md)

An AI-native personal study workspace for China's postgraduate entrance examination.

GoPost v0.0.1 Foundation provides a second-by-second exam countdown, a daily workspace,
three subject areas, persistent tasks, synchronized board/list/Markdown views, and
single-user session authentication. It uses Vue 3, TypeScript, FastAPI and SQLite.

- [GoPost website](https://gopost.avecove.com)
- [Product requirements](PRD.md) · [Design](DESIGN.md) · [Architecture](ARCHITECTURE.md)
- [Roadmap](ROADMAP.md) · [Status](STATUS.md) · [Changelog](CHANGELOG.md)
- [Deployment](deploy/README.md)

## Local development

Python 3.12+ and Node.js 22 are recommended.

```sh
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
cd frontend
npm ci
npm run build
cd ..
```

Create a private password hash using `backend.auth.hash_password`, and set
`GOPOST_PASSWORD_HASH`, `GOPOST_ORIGIN=http://127.0.0.1:8765`,
`GOPOST_SECURE_COOKIE=0` and `GOPOST_DB=data/gopost.sqlite3` in the local process
environment. Start `.venv/bin/uvicorn backend.app:app --host 127.0.0.1 --port 8765`.

Run `.venv/bin/python -m pytest -q`. For frontend hot reload use
`GOPOST_ORIGIN=http://localhost:5173` on the backend and `npm run dev` in frontend.

The public repository contains no production credentials, private tasks or database backups.

For the browser smoke test, start the local backend on a fresh disposable database
with password `test-only-password` (or set `GOPOST_TEST_PASSWORD`), then run
`cd frontend && npx playwright install chromium && npx playwright test`.

[Agent setup](integrations/README.md) · Connect and Memory preview. See [validation](STATUS.md).
