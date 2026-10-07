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

CREATE TABLE IF NOT EXISTS votes (
    vote_id INTEGER PRIMARY KEY,        -- SaliDBAanestys.AanestysId of the row kept
    language TEXT NOT NULL,             -- fi, or sv when the vote has no Finnish row
    session_year INTEGER NOT NULL,      -- IstuntoVPVuosi (valtiopäivät year)
    session_number INTEGER NOT NULL,
    vote_number INTEGER NOT NULL,       -- session-wide; "(äänestys N)" in the minutes
    session_date TEXT,                  -- local date of AanestysAlkuaika (IstuntoPvm is UTC-shifted)
    started_at TEXT,
    annulled INTEGER NOT NULL DEFAULT 0,
    title TEXT,                         -- AanestysOtsikko, verbatim
    item_title TEXT,                    -- KohtaOtsikko
    item_stage TEXT,                    -- KohtaKasittelyVaihe
    matter TEXT,                        -- AanestysValtiopaivaasia, e.g. "HE 9/2015 vp"
    matter_url TEXT,
    minutes_id TEXT,                    -- AanestysPoytakirja, e.g. "PTK 28/2015 vp"
    minutes_url TEXT,
    result_url TEXT,
    jaa INTEGER, ei INTEGER, tyhjia INTEGER, poissa INTEGER, total INTEGER,
    -- direction: what Jaa and Ei meant, only with evidence; NULL labels = unknown
    jaa_label TEXT,
    ei_label TEXT,
    direction_source TEXT,              -- minutes
    evidence TEXT,                      -- verbatim minutes sentence
    direction_note TEXT,                -- why labels are NULL, or a cross-check remark
    title_jaa_label TEXT,               -- from titles that spell out "… JAA / … EI" (2025→)
    title_ei_label TEXT,
    source_url TEXT NOT NULL,
    loaded_at TEXT NOT NULL,
    UNIQUE (session_year, session_number, vote_number)
);

-- per-MP choices; no UNIQUE (vote_id, person_id) and no FK to members: a source duplicate or an
-- unknown person is stored and reported (mp_vote_loads.check_note), never rejected
CREATE TABLE IF NOT EXISTS mp_votes (
    row_id INTEGER PRIMARY KEY,         -- SaliDBAanestysEdustaja.EdustajaId
    vote_id INTEGER NOT NULL REFERENCES votes(vote_id) ON DELETE CASCADE,
    person_id INTEGER,                  -- EdustajaHenkiloNumero; NULL only if the source is empty
    group_code TEXT,                    -- EdustajaRyhmaLyhenne, raw (sd, kok, r …)
    choice TEXT NOT NULL,               -- EdustajaAanestys as given: Jaa | Ei | Tyhjää | Poissa
    first_name TEXT,                    -- as given, for auditing only; identity is person_id
    last_name TEXT
);
CREATE INDEX IF NOT EXISTS mp_votes_vote ON mp_votes(vote_id);
CREATE INDEX IF NOT EXISTS mp_votes_person ON mp_votes(person_id);
CREATE TABLE IF NOT EXISTS vote_documents (
    row_id INTEGER PRIMARY KEY,         -- SaliDBAanestysAsiakirja.AsiakirjaId
    vote_id INTEGER NOT NULL REFERENCES votes(vote_id) ON DELETE CASCADE,
    document TEXT NOT NULL,             -- Asiakirja, e.g. "VaVM 1/2015"
    document_url TEXT
);
CREATE INDEX IF NOT EXISTS vote_documents_vote ON vote_documents(vote_id);
-- one row per vote whose MP rows and documents were fetched: the resume marker (a vote may have
-- no documents) and the check of per-MP counts against the vote's totals
CREATE TABLE IF NOT EXISTS mp_vote_loads (
    vote_id INTEGER PRIMARY KEY REFERENCES votes(vote_id) ON DELETE CASCADE,
    mp_rows INTEGER NOT NULL,
    document_rows INTEGER NOT NULL,
    fetch_attempts INTEGER NOT NULL,    -- MP-row fetches merged; offset pages return random subsets
    counts_match INTEGER NOT NULL,      -- Jaa/Ei/Tyhjää/Poissa counts equal votes.jaa/ei/tyhjia/poissa
    check_note TEXT,                    -- every deviation found, or NULL
    loaded_at TEXT NOT NULL
);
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
