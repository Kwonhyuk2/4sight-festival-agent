import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, Optional


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.connection = sqlite3.connect(str(self.path), check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self) -> None:
        with self._lock:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS briefings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    approved_at TEXT,
                    approved_by TEXT
                );
                CREATE TABLE IF NOT EXISTS plans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    briefing_id INTEGER NOT NULL UNIQUE,
                    created_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    FOREIGN KEY (briefing_id) REFERENCES briefings(id)
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            self.connection.commit()

    def execute(self, sql: str, parameters: Iterable[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self.connection.execute(sql, tuple(parameters))
            self.connection.commit()
            return cursor

    def one(self, sql: str, parameters: Iterable[Any] = ()) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self.connection.execute(sql, tuple(parameters)).fetchone()
            return dict(row) if row else None

    def all(self, sql: str, parameters: Iterable[Any] = ()) -> list[Dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self.connection.execute(sql, tuple(parameters)).fetchall()]

    @staticmethod
    def encode(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    def decode(value: str) -> Any:
        return json.loads(value)

    def close(self) -> None:
        with self._lock:
            self.connection.close()
