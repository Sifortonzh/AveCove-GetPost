import sqlite3
from contextlib import contextmanager
from pathlib import Path


def connect(path: Path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def migrate(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with transaction(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)")
        for migration in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if db.execute("SELECT 1 FROM migrations WHERE name=?", (migration.name,)).fetchone():
                continue
            try:
                db.executescript(
                    "BEGIN IMMEDIATE;\n" + migration.read_text() +
                    "\nINSERT INTO migrations(name) VALUES ('" + migration.name + "');\nCOMMIT;"
                )
            except sqlite3.Error:
                db.rollback()
                raise


@contextmanager
def transaction(path: Path, write=False):
    db = connect(path)
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
