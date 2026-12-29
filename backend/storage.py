import json
from contextlib import closing
from pathlib import Path
import sqlite3


class RunStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, created_utc TEXT, summary TEXT, payload TEXT)""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def save(self, run):
        summary = {key: value for key, value in run.items()
                   if key not in ("time_ms", "position_deg")}
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO runs VALUES (?, ?, ?, ?)",
                       (run["id"], run["created_utc"], json.dumps(summary), json.dumps(run)))

    def recent(self):
        with closing(self.connect()) as db:
            return [json.loads(row[0]) for row in db.execute(
                "SELECT summary FROM runs ORDER BY created_utc DESC, id DESC LIMIT 50")]

    def get(self, run_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
            return json.loads(row[0]) if row else None
