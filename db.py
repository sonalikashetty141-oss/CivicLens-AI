"""SQLite storage for CivicLens AI reports."""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("civiclens.db")
UPLOAD_DIR = Path("uploads")
STATUSES = ["Submitted", "Under Review", "In Progress", "Resolved", "Rejected"]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    UPLOAD_DIR.mkdir(exist_ok=True)
    with get_conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                description TEXT NOT NULL,
                area TEXT,
                lat REAL,
                lon REAL,
                image_path TEXT,
                category TEXT,
                summary TEXT,
                severity TEXT,
                priority TEXT,
                reason TEXT,
                confidence REAL,
                uncertain INTEGER DEFAULT 0,
                ai_mode TEXT,
                status TEXT DEFAULT 'Submitted',
                duplicate_of INTEGER
            )"""
        )


def add_report(data: dict) -> int:
    data = {**data, "created_at": datetime.now().isoformat(timespec="seconds")}
    cols = ", ".join(data.keys())
    marks = ", ".join("?" for _ in data)
    with get_conn() as c:
        cur = c.execute(f"INSERT INTO reports ({cols}) VALUES ({marks})", list(data.values()))
        return cur.lastrowid


def save_image(image_bytes: bytes, suffix: str = ".jpg") -> str:
    UPLOAD_DIR.mkdir(exist_ok=True)
    name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}{suffix}"
    path = UPLOAD_DIR / name
    path.write_bytes(image_bytes)
    return str(path)


def list_reports():
    with get_conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM reports ORDER BY id DESC")]


def update_status(report_id: int, status: str):
    with get_conn() as c:
        c.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))
