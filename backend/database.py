import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent / "talivra.db"


class Database:
    def __init__(self):
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS cvs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                parsed_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                url TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'saved',
                match_score REAL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        self.conn.commit()

    # ─── CV Operations ───
    def save_cv(self, filename: str, filepath: str, parsed: dict) -> int:
        now = datetime.utcnow().isoformat()
        cur = self.conn.execute(
            "INSERT INTO cvs (filename, filepath, parsed_json, created_at) VALUES (?, ?, ?, ?)",
            (filename, filepath, json.dumps(parsed), now)
        )
        self.conn.commit()
        return cur.lastrowid

    def get_cv(self, cv_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM cvs WHERE id = ?", (cv_id,)).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "filename": row["filename"],
            "filepath": row["filepath"],
            "parsed": json.loads(row["parsed_json"]),
            "created_at": row["created_at"]
        }

    def get_all_cvs(self) -> list:
        rows = self.conn.execute("SELECT id, filename, created_at FROM cvs ORDER BY created_at DESC").fetchall()
        return [{"id": r["id"], "filename": r["filename"], "created_at": r["created_at"]} for r in rows]

    # ─── Job Operations ───
    def save_job(self, job: dict) -> int:
        now = datetime.utcnow().isoformat()
        cur = self.conn.execute(
            """INSERT INTO jobs (title, company, location, description, url, source, status, match_score, notes, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                job.get("title", ""),
                job.get("company", ""),
                job.get("location", ""),
                job.get("description", ""),
                job.get("url", ""),
                job.get("source", ""),
                job.get("status", "saved"),
                job.get("match_score", 0),
                job.get("notes", ""),
                now, now
            )
        )
        self.conn.commit()
        return cur.lastrowid

    def get_jobs(self, status: str = None) -> list:
        if status:
            rows = self.conn.execute("SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]

    def update_job_status(self, job_id: int, status: str):
        now = datetime.utcnow().isoformat()
        self.conn.execute("UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?", (status, now, job_id))
        self.conn.commit()

    def delete_job(self, job_id: int):
        self.conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        self.conn.commit()

    def get_stats(self) -> dict:
        total = self.conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        applied = self.conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'applied'").fetchone()[0]
        interviewing = self.conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'interviewing'").fetchone()[0]
        offered = self.conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'offered'").fetchone()[0]
        cvs = self.conn.execute("SELECT COUNT(*) FROM cvs").fetchone()[0]
        return {
            "total_jobs": total,
            "applied": applied,
            "interviewing": interviewing,
            "offered": offered,
            "cvs_uploaded": cvs
        }


db = Database()