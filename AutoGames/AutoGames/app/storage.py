
import json
import sqlite3
from contextlib import contextmanager
from typing import Dict, Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE,
    title TEXT,
    date_text TEXT,
    category TEXT,
    payload_json TEXT NOT NULL,
    posted INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_posts_posted ON posts(posted);
"""

class Storage:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with self.conn() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def conn(self):
        con = sqlite3.connect(self.db_path)
        try:
            yield con
        finally:
            con.commit()
            con.close()

    def seen(self, url: str) -> bool:
        with self.conn() as con:
            cur = con.execute("SELECT 1 FROM posts WHERE url=? LIMIT 1", (url,))
            return cur.fetchone() is not None

    def add_post(self, url: str, title: str, date_text: str, category: str, payload: Dict[str, Any], posted: int = 0):
        with self.conn() as con:
            con.execute(
                "INSERT OR IGNORE INTO posts(url,title,date_text,category,payload_json,posted) VALUES(?,?,?,?,?,?)",
                (url, title, date_text, category, json.dumps(payload), posted)
            )

    def mark_posted(self, url: str):
        with self.conn() as con:
            con.execute("UPDATE posts SET posted=1 WHERE url=?", (url,))

    def get_unposted(self, limit: int = 20):
        with self.conn() as con:
            cur = con.execute("SELECT url, payload_json FROM posts WHERE posted=0 ORDER BY id ASC LIMIT ?", (limit,))
            for url, js in cur.fetchall():
                yield url, json.loads(js)
