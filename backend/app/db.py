from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "analytics_local.db"


class Database:
    """Supports PostgreSQL via DATABASE_URL with automatic SQLite fallback for local dev/tests."""

    def __init__(self, database_url: Optional[str] = None):
        self.database_url = database_url or os.getenv("DATABASE_URL") or f"sqlite:///{DEFAULT_SQLITE_PATH}"
        self.is_postgres = self.database_url.startswith("postgresql://") or self.database_url.startswith("postgres://")
        self.placeholder = "%s" if self.is_postgres else "?"

    def _sqlite_path(self) -> str:
        if self.database_url == "sqlite:///:memory:":
            return ":memory:"
        return self.database_url.replace("sqlite:///", "", 1)

    @contextmanager
    def connect(self) -> Generator[Any, None, None]:
        if self.is_postgres:
            import psycopg2
            import psycopg2.extras

            conn = psycopg2.connect(self.database_url)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            conn = sqlite3.connect(self._sqlite_path())
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            cur = conn.cursor()
            if self.is_postgres:
                schema_path = Path(__file__).resolve().parent.parent / "schema.sql"
                cur.execute(schema_path.read_text(encoding="utf-8"))
            else:
                cur.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS analytics_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        metric_date TEXT NOT NULL,
                        region TEXT NOT NULL,
                        category TEXT NOT NULL,
                        channel TEXT NOT NULL,
                        status TEXT NOT NULL,
                        revenue REAL NOT NULL CHECK (revenue >= 0),
                        cost REAL NOT NULL CHECK (cost >= 0),
                        units_sold INTEGER NOT NULL CHECK (units_sold >= 0)
                    );
                    CREATE INDEX IF NOT EXISTS idx_analytics_date_region
                        ON analytics_records (metric_date, region);
                    CREATE INDEX IF NOT EXISTS idx_analytics_category_channel
                        ON analytics_records (category, channel);
                    CREATE INDEX IF NOT EXISTS idx_analytics_status
                        ON analytics_records (status);
                    """
                )

    def fetch_one(self, query: str, params: Tuple[Any, ...] | List[Any] = ()) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            if self.is_postgres:
                import psycopg2.extras

                cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                cur.execute(query, params)
                row = cur.fetchone()
                return dict(row) if row is not None else None
            else:
                cur = conn.cursor()
                cur.execute(query, params)
                row = cur.fetchone()
                return dict(row) if row is not None else None

    def fetch_all(self, query: str, params: Tuple[Any, ...] | List[Any] = ()) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if self.is_postgres:
                import psycopg2.extras

                cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                cur.execute(query, params)
                return [dict(r) for r in cur.fetchall()]
            else:
                cur = conn.cursor()
                cur.execute(query, params)
                return [dict(r) for r in cur.fetchall()]


db = Database()
