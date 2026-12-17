"""Player profiles in SQLite. One row per profile: the raw profile (the same shape as profiles/*.toml) as JSON.

`imports` remembers which bundled files were brought in, so each is imported once: a profile edited or
deleted in the database is not overwritten or resurrected by the next start.
"""
from __future__ import annotations

import json
import re
import sqlite3
import tomllib
from contextlib import closing
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    raw        TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS imports (
    id          TEXT PRIMARY KEY,
    imported_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise ValueError("the profile needs a name with at least one letter or digit")
    return s[:64]


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db, db:
            db.executescript(SCHEMA)

    def _open(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def import_bundled(self, folder: Path) -> list[str]:
        """Insert every *.toml of `folder` that was never imported before. Returns the ids added."""
        added = []
        if not folder.is_dir():
            return added
        with closing(self._open()) as db, db:
            done = {r[0] for r in db.execute("SELECT id FROM imports")}
            for path in sorted(folder.glob("*.toml")):
                pid = slug(path.stem)
                if pid in done:
                    continue
                with open(path, "rb") as f:
                    raw = tomllib.load(f)
                db.execute("INSERT OR IGNORE INTO profiles (id, name, raw) VALUES (?, ?, ?)",
                           (pid, raw.get("name", path.stem), json.dumps(raw)))
                db.execute("INSERT INTO imports (id) VALUES (?)", (pid,))
                added.append(pid)
        return added

    def list(self) -> list[dict[str, str]]:
        with closing(self._open()) as db:
            return [{"id": i, "name": n, "updated_at": u}
                    for i, n, u in db.execute("SELECT id, name, updated_at FROM profiles ORDER BY name COLLATE NOCASE, id")]

    def get(self, pid: str) -> dict[str, Any] | None:
        with closing(self._open()) as db:
            row = db.execute("SELECT raw FROM profiles WHERE id = ?", (pid,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, pid: str, raw: dict[str, Any]) -> None:
        with closing(self._open()) as db, db:
            db.execute("INSERT INTO profiles (id, name, raw) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                       "name = excluded.name, raw = excluded.raw, updated_at = datetime('now')",
                       (pid, raw.get("name", pid), json.dumps(raw)))

    def delete(self, pid: str) -> bool:
        with closing(self._open()) as db, db:
            return db.execute("DELETE FROM profiles WHERE id = ?", (pid,)).rowcount > 0
