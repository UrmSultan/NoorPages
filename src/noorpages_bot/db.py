from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from pathlib import Path

import aiosqlite


@dataclass(frozen=True, slots=True)
class User:
    id: int
    tg_id: int
    tg_username: str | None
    display_name: str | None
    daily_min_pages: int
    current_page: int


@dataclass(frozen=True, slots=True)
class ReadingEvent:
    id: int
    user_id: int
    day: str
    pages_delta: int
    new_page: int
    created_at: str


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tg_id INTEGER NOT NULL UNIQUE,
  tg_username TEXT,
  display_name TEXT,
  daily_min_pages INTEGER NOT NULL DEFAULT 3,
  current_page INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reading_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  day TEXT NOT NULL,
  pages_delta INTEGER NOT NULL,
  new_page INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reading_log_user_day ON reading_log(user_id, day);
"""


def _now_iso(tz: tzinfo) -> str:
    return datetime.now(tz).replace(microsecond=0).isoformat()


def _today_in_tz(tz: tzinfo) -> str:
    return datetime.now(tz).date().isoformat()


async def _fetchone(conn: aiosqlite.Connection, sql: str, params: tuple[object, ...]) -> aiosqlite.Row | None:
    cur = await conn.execute(sql, params)
    try:
        row = await cur.fetchone()
    finally:
        await cur.close()
    return row


class Database:
    def __init__(self, db_path: Path, *, tz: tzinfo) -> None:
        self._db_path = db_path
        self._tz = tz

    def connect(self) -> aiosqlite.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return aiosqlite.connect(self._db_path.as_posix())

    async def init(self) -> None:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            await conn.executescript(SCHEMA_SQL)
            # lightweight migration from older schema versions
            cols = await conn.execute_fetchall("PRAGMA table_info(users)")
            col_names = {str(r["name"]) for r in cols}
            if "current_page" not in col_names:
                await conn.execute("ALTER TABLE users ADD COLUMN current_page INTEGER NOT NULL DEFAULT 0")

            cols_rl = await conn.execute_fetchall("PRAGMA table_info(reading_log)")
            col_names_rl = {str(r["name"]) for r in cols_rl}
            # Old schema had book_id; keep column if exists, but new code won't use it.
            if "book_id" in col_names_rl:
                # nothing to do; avoid destructive migrations in MVP
                pass
            await conn.commit()

    async def upsert_user(
        self,
        tg_id: int,
        tg_username: str | None,
        display_name: str | None,
    ) -> User:
        created_at = _now_iso(self._tz)
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            await conn.execute(
                """
                INSERT INTO users (tg_id, tg_username, display_name, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(tg_id) DO UPDATE SET
                  tg_username=excluded.tg_username,
                  display_name=excluded.display_name
                """,
                (tg_id, tg_username, display_name, created_at),
            )
            await conn.commit()

            row = await _fetchone(
                conn,
                "SELECT id, tg_id, tg_username, display_name, daily_min_pages, current_page FROM users WHERE tg_id=?",
                (tg_id,),
            )
            assert row is not None
            return User(
                id=int(row["id"]),
                tg_id=int(row["tg_id"]),
                tg_username=row["tg_username"],
                display_name=row["display_name"],
                daily_min_pages=int(row["daily_min_pages"]),
                current_page=int(row["current_page"]),
            )

    async def set_daily_min(self, user_id: int, pages: int) -> None:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            await conn.execute(
                "UPDATE users SET daily_min_pages=? WHERE id=?",
                (pages, user_id),
            )
            await conn.commit()

    async def get_user_by_tg_id(self, tg_id: int) -> User | None:
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            row = await _fetchone(
                conn,
                "SELECT id, tg_id, tg_username, display_name, daily_min_pages, current_page FROM users WHERE tg_id=?",
                (tg_id,),
            )
            if row is None:
                return None
            return User(
                id=int(row["id"]),
                tg_id=int(row["tg_id"]),
                tg_username=row["tg_username"],
                display_name=row["display_name"],
                daily_min_pages=int(row["daily_min_pages"]),
                current_page=int(row["current_page"]),
            )
    async def add_pages(self, user_id: int, delta: int) -> ReadingEvent:
        if delta == 0:
            raise ValueError("Delta cannot be 0")
        created_at = _now_iso(self._tz)
        day = _today_in_tz(self._tz)

        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            row = await _fetchone(conn, "SELECT current_page FROM users WHERE id=?", (user_id,))
            if row is None:
                raise ValueError("User not found")
            current_page = int(row["current_page"])
            new_page = max(0, current_page + delta)

            await conn.execute(
                "UPDATE users SET current_page=? WHERE id=?",
                (new_page, user_id),
            )
            cur = await conn.execute(
                """
                INSERT INTO reading_log (user_id, day, pages_delta, new_page, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, day, delta, new_page, created_at),
            )
            await conn.commit()

            return ReadingEvent(
                id=int(cur.lastrowid),
                user_id=user_id,
                day=day,
                pages_delta=delta,
                new_page=new_page,
                created_at=created_at,
            )

    async def set_page(self, user_id: int, new_page: int) -> ReadingEvent:
        if new_page < 0:
            raise ValueError("Page cannot be negative")
        created_at = _now_iso(self._tz)
        day = _today_in_tz(self._tz)

        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            row = await _fetchone(conn, "SELECT current_page FROM users WHERE id=?", (user_id,))
            if row is None:
                raise ValueError("User not found")
            current_page = int(row["current_page"])
            delta = new_page - current_page
            if delta == 0:
                raise ValueError("Already at this page")

            await conn.execute(
                "UPDATE users SET current_page=? WHERE id=?",
                (new_page, user_id),
            )
            cur = await conn.execute(
                """
                INSERT INTO reading_log (user_id, day, pages_delta, new_page, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, day, delta, new_page, created_at),
            )
            await conn.commit()

            return ReadingEvent(
                id=int(cur.lastrowid),
                user_id=user_id,
                day=day,
                pages_delta=delta,
                new_page=new_page,
                created_at=created_at,
            )

    async def get_today_total(self, user_id: int) -> int:
        day = _today_in_tz(self._tz)
        async with self.connect() as conn:
            conn.row_factory = aiosqlite.Row
            row = await _fetchone(
                conn,
                "SELECT COALESCE(SUM(pages_delta), 0) AS total FROM reading_log WHERE user_id=? AND day=?",
                (user_id, day),
            )
            assert row is not None
            return int(row["total"])

