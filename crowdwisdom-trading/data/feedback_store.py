"""data/feedback_store.py — SQLite feedback persistence."""
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, List
from data.models import Feedback, FeedbackRating
from utils.config import get_settings
from utils.logger import get_logger
log = get_logger(__name__)

_SQL = """
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT, message_id TEXT, rating TEXT,
    comment TEXT, question TEXT, answer TEXT, timestamp TEXT
);
CREATE INDEX IF NOT EXISTS idx_rating ON feedback(rating);
"""

@contextmanager
def _db() -> Generator[sqlite3.Connection, None, None]:
    path = get_settings().feedback_db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(_SQL)
        yield conn
        conn.commit()
    finally:
        conn.close()

def save_feedback(fb: Feedback) -> int:
    with _db() as conn:
        cur = conn.execute(
            "INSERT INTO feedback (session_id,message_id,rating,comment,question,answer,timestamp) VALUES (?,?,?,?,?,?,?)",
            (fb.session_id, fb.message_id, fb.rating.value, fb.comment, fb.question, fb.answer, fb.timestamp.isoformat()),
        )
        return cur.lastrowid

def get_low_rated(limit: int = 20) -> List[Feedback]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM feedback WHERE rating='thumbs_down' ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_row(r) for r in rows]

def get_all(limit: int = 200) -> List[Feedback]:
    with _db() as conn:
        rows = conn.execute("SELECT * FROM feedback ORDER BY timestamp DESC LIMIT ?", (limit,)).fetchall()
    return [_row(r) for r in rows]

def rating_summary() -> dict:
    with _db() as conn:
        rows = conn.execute("SELECT rating, COUNT(*) as cnt FROM feedback GROUP BY rating").fetchall()
    return {r["rating"]: r["cnt"] for r in rows}

def _row(row) -> Feedback:
    return Feedback(
        session_id=row["session_id"], message_id=row["message_id"],
        rating=FeedbackRating(row["rating"]), comment=row["comment"],
        question=row["question"], answer=row["answer"],
        timestamp=datetime.fromisoformat(row["timestamp"]),
    )
