"""SQLite 存取層。

設計要点：

- 每次操作開一條短連線，避免多執行緒共用連線（`check_same_thread`）。
- 啟用 WAL 與 `busy_timeout`，讓 TCP 伺服器與 UI 同時讀寫時不會互鎖。
- `with sqlite3.connect()` 只處理交易、不會關閉連線，因此自行包 `_connection()`。
"""

import difflib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from ..config import DEFAULT_DB_PATH, DEFAULT_SEED_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS qa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    question_key TEXT NOT NULL UNIQUE,
    answer TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '報價',
    query_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    client TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    total INTEGER NOT NULL,
    quote_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    client TEXT NOT NULL,
    text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quotes_created ON quotes(id DESC);
CREATE INDEX IF NOT EXISTS idx_chat_created ON chat(id DESC);
"""


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def question_key(text: str) -> str:
    """比對用 key：去掉尾端的問號、句號與所有空白，並轉小寫。"""
    text = (text or "").strip().rstrip("?？。！! ")
    return re.sub(r"\s+", "", text).lower()


class Database:
    """報價系統的資料存取物件。"""

    def __init__(self, path=None, seed_path=None):
        self.path = Path(path) if path else DEFAULT_DB_PATH
        self.seed_path = Path(seed_path) if seed_path else DEFAULT_SEED_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA busy_timeout=5000")
            conn.executescript(SCHEMA)
        self._seed()

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------ 初始化

    def _seed(self):
        """資料庫是空的才寫入種子問答；重開不會覆蓋既有內容。"""
        with self._connection() as conn:
            if conn.execute("SELECT COUNT(*) FROM qa").fetchone()[0]:
                return
        if not self.seed_path.exists():
            return
        data = json.loads(self.seed_path.read_text(encoding="utf-8"))
        pairs = [(row["question"], row["answer"]) for row in data] if isinstance(data, list) else list(data.items())
        with self._connection() as conn:
            for question, answer in pairs:
                conn.execute(
                    "INSERT OR IGNORE INTO qa (question, question_key, answer, created_at) VALUES (?, ?, ?, ?)",
                    (question, question_key(question), answer, now()),
                )

    # ------------------------------------------------------------------ 問答

    def get_answer(self, question: str):
        """命中時累計查詢次數並回傳答案；沒命中回 None。"""
        key = question_key(question)
        if not key:
            return None
        with self._connection() as conn:
            row = conn.execute("SELECT id, answer FROM qa WHERE question_key = ?", (key,)).fetchone()
            if row is None:
                return None
            conn.execute("UPDATE qa SET query_count = query_count + 1 WHERE id = ?", (row["id"],))
            return row["answer"]

    def add_question(self, question: str, answer: str, category: str = "報價") -> int:
        question, answer = (question or "").strip(), (answer or "").strip()
        if not question or not answer:
            raise ValueError("問題與答案都不能空白")
        key = question_key(question)
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO qa (question, question_key, answer, category, created_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(question_key) DO UPDATE SET answer = excluded.answer, category = excluded.category",
                (question, key, answer, category, now()),
            )
            return conn.execute("SELECT id FROM qa WHERE question_key = ?", (key,)).fetchone()[0]

    def delete_question(self, question_id: int) -> bool:
        with self._connection() as conn:
            return conn.execute("DELETE FROM qa WHERE id = ?", (question_id,)).rowcount > 0

    def list_questions(self):
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT id, question, question_key, answer, category, query_count FROM qa ORDER BY id"
            ).fetchall()
        return [dict(row) for row in rows]

    def find_similar(self, question: str, limit: int = 3, cutoff: float = 0.45):
        """以 difflib 找相似問題；中文短句額外用「互相包含」加分。"""
        key = question_key(question)
        if not key:
            return []
        scored = []
        for row in self.list_questions():
            ratio = difflib.SequenceMatcher(None, key, row["question_key"]).ratio()
            if key in row["question_key"] or row["question_key"] in key:
                ratio = max(ratio, 0.9)
            if ratio >= cutoff:
                scored.append((ratio, row["question"]))
        scored.sort(reverse=True)
        return [question for _, question in scored[:limit]]

    def top_questions(self, limit: int = 5):
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT question, query_count FROM qa WHERE query_count > 0 "
                "ORDER BY query_count DESC, question LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"question": row["question"], "count": row["query_count"]} for row in rows]

    # ------------------------------------------------------------------ 報價

    def save_quote(self, client: str, spec: dict, quote: dict) -> int:
        with self._connection() as conn:
            cursor = conn.execute(
                "INSERT INTO quotes (created_at, client, spec_json, total, quote_json) VALUES (?, ?, ?, ?, '{}')",
                (now(), client, json.dumps(spec, ensure_ascii=False), quote["first_period_total"]),
            )
            quote_id = cursor.lastrowid
            quote["quote_id"] = quote_id
            conn.execute(
                "UPDATE quotes SET quote_json = ? WHERE id = ?",
                (json.dumps(quote, ensure_ascii=False), quote_id),
            )
        return quote_id

    def recent_quotes(self, limit: int = 20):
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT id, created_at, client, total FROM quotes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def get_quote(self, quote_id: int):
        with self._connection() as conn:
            row = conn.execute("SELECT * FROM quotes WHERE id = ?", (quote_id,)).fetchone()
        if row is None:
            return None
        quote = json.loads(row["quote_json"])
        quote["quote_id"] = row["id"]
        quote["client"] = row["client"]
        quote["created_at"] = row["created_at"]
        return quote

    # ------------------------------------------------------------------ 討論

    def log_chat(self, client: str, text: str):
        with self._connection() as conn:
            conn.execute("INSERT INTO chat (created_at, client, text) VALUES (?, ?, ?)", (now(), client, text))

    def recent_chat(self, limit: int = 50):
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT id, created_at, client, text FROM chat ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in reversed(rows)]

    # ------------------------------------------------------------------ 統計

    def stats(self):
        with self._connection() as conn:
            def count(sql):
                return conn.execute(sql).fetchone()[0]

            return {
                "question_count": count("SELECT COUNT(*) FROM qa"),
                "total_queries": count("SELECT COALESCE(SUM(query_count), 0) FROM qa"),
                "quote_count": count("SELECT COUNT(*) FROM quotes"),
                "chat_count": count("SELECT COUNT(*) FROM chat"),
                "top": self.top_questions(5),
            }
