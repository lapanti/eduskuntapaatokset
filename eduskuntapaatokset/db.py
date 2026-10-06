"""SQLite schema and helpers.

Raw DDL, no ORM, same conventions as ``an external dataset``: plural snake_case tables, ISO-text
dates, multi-valued data in child tables (no JSON columns), idempotent upserts that never commit —
the caller commits.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path("data/eduskunta.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    person_id INTEGER PRIMARY KEY,      -- MemberOfParliament.personId = EdustajaHenkiloNumero
    last_name TEXT NOT NULL,
    first_name TEXT,                    -- KutsumaNimi (name in use)
    full_first_names TEXT,              -- EtunimetNimi
    sort_name TEXT,                     -- LajitteluNimi
    person_type TEXT,                   -- Henkilo/@tyyppiKoodi, e.g. Kansanedustaja; may be NULL
    birth_year INTEGER,
    birth_place TEXT,
    death_date TEXT,
    gender TEXT,
    home_municipality TEXT,
    profession TEXT,
    mp_ended_date TEXT,                 -- KansanedustajuusPaattynytPvm
    party TEXT,                         -- API `party` column: English group name, current MPs only
    minister INTEGER NOT NULL DEFAULT 0,
    current_group_code TEXT,            -- e.g. r01, sd01 (raw eduskunta code)
    current_group_name TEXT,
    current_district_code TEXT,         -- e.g. uus02
    current_district_name TEXT,
    source_url TEXT NOT NULL,
    loaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS member_terms (
    person_id INTEGER NOT NULL REFERENCES members(person_id) ON DELETE CASCADE,
    start_date TEXT,
    end_date TEXT
);
CREATE INDEX IF NOT EXISTS member_terms_person ON member_terms(person_id);
CREATE TABLE IF NOT EXISTS member_districts (
    person_id INTEGER NOT NULL REFERENCES members(person_id) ON DELETE CASCADE,
    code TEXT,
    name TEXT,
    start_date TEXT,
    end_date TEXT,
    is_current INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS member_districts_person ON member_districts(person_id);
CREATE TABLE IF NOT EXISTS member_groups (
    person_id INTEGER NOT NULL REFERENCES members(person_id) ON DELETE CASCADE,
    code TEXT,
    name TEXT,
    start_date TEXT,
    end_date TEXT,
    is_current INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS member_groups_person ON member_groups(person_id);
CREATE TABLE IF NOT EXISTS member_minister_posts (
    person_id INTEGER NOT NULL REFERENCES members(person_id) ON DELETE CASCADE,
    title TEXT,
    cabinet TEXT,
    start_date TEXT,
    end_date TEXT
);
CREATE INDEX IF NOT EXISTS member_minister_posts_person ON member_minister_posts(person_id);
"""


def connect(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open (and create) the database, apply the schema, return the connection."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def upsert(conn: sqlite3.Connection, table: str, row: dict, key: str) -> None:
    """INSERT … ON CONFLICT(key) DO UPDATE every other column. Does not commit."""
    cols = list(row)
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c != key)
    conn.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)}) "
        f"ON CONFLICT({key}) DO UPDATE SET {updates}",
        row,
    )


def insert_many(conn: sqlite3.Connection, table: str, rows: list[dict]) -> None:
    """Plain INSERT of dict rows sharing the same keys. Does not commit."""
    if not rows:
        return
    cols = list(rows[0])
    conn.executemany(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})",
        rows,
    )
