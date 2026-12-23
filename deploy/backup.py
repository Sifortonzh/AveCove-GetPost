"""Create an online SQLite snapshot and verify that it can be opened independently."""
import argparse
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def verify(path: Path):
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity check failed")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"tasks", "task_events", "sessions", "migrations"}.issubset(tables):
            raise RuntimeError("Expected tables are missing")


def backup(source: Path, directory: Path):
    os.umask(0o077)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = directory / f"gopost-{stamp}.sqlite3"
    fd, temporary = tempfile.mkstemp(dir=directory, suffix=".tmp")
    os.close(fd)
    temporary = Path(temporary)
    try:
        src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
        dst = sqlite3.connect(temporary)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        verify(temporary)
        temporary.rename(output)
        return output
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    print(backup(args.source.resolve(), args.directory.resolve()))
