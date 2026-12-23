CREATE TABLE tasks (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description_md TEXT NOT NULL DEFAULT '',
    subject_code TEXT NOT NULL CHECK(subject_code IN ('101','201','306')),
    priority TEXT NOT NULL CHECK(priority IN ('P0','P1','P2','P3')),
    status TEXT NOT NULL CHECK(status IN ('todo','doing','done')),
    origin TEXT NOT NULL DEFAULT 'manual',
    estimated_minutes INTEGER NOT NULL CHECK(estimated_minutes BETWEEN 0 AND 1440),
    scheduled_for TEXT NOT NULL,
    completed_at TEXT,
    postpone_count INTEGER NOT NULL DEFAULT 0,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    deleted_at TEXT
);
CREATE TABLE task_events (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(id),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX tasks_schedule ON tasks(scheduled_for, status, deleted_at);
CREATE INDEX events_task ON task_events(task_id, created_at);
CREATE TABLE sessions (
    token_hash TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
