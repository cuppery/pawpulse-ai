"""SQLite helpers. One short-lived connection per request keeps the demo
deployable as a single Python service with zero external infrastructure."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from backend import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
    id TEXT PRIMARY KEY,
    pet_name TEXT NOT NULL,
    species TEXT NOT NULL,
    breed TEXT NOT NULL DEFAULT 'Mixed Breed',
    age_months INTEGER NOT NULL DEFAULT 12,
    gender TEXT NOT NULL DEFAULT 'Unknown',
    city TEXT NOT NULL DEFAULT 'Kuala Lumpur',
    condition TEXT NOT NULL DEFAULT 'healthy',
    urgency INTEGER NOT NULL DEFAULT 3,
    theme TEXT NOT NULL DEFAULT 'rescue',
    headline TEXT NOT NULL DEFAULT '',
    story TEXT NOT NULL DEFAULT '',
    photo_url TEXT NOT NULL DEFAULT '/assets/pet-placeholder.svg',
    rescue_name TEXT NOT NULL DEFAULT 'Paws & Hearts Rescue',
    rescue_verified INTEGER NOT NULL DEFAULT 1,
    shelter_followers INTEGER NOT NULL DEFAULT 1500,
    goal_amount REAL NOT NULL,
    raised_amount REAL NOT NULL DEFAULT 0,
    base_raised REAL NOT NULL DEFAULT 0,
    days_left INTEGER NOT NULL DEFAULT 10,
    match_active INTEGER NOT NULL DEFAULT 0,
    photo_quality REAL NOT NULL DEFAULT 66,
    has_video INTEGER NOT NULL DEFAULT 0,
    unit_singular TEXT NOT NULL DEFAULT 'day of care',
    unit_plural TEXT NOT NULL DEFAULT 'days of care',
    unit_price REAL NOT NULL DEFAULT 10,
    cost_items TEXT NOT NULL DEFAULT '[]',
    updates TEXT NOT NULL DEFAULT '[]',
    is_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS donors (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT 'Kuala Lumpur',
    species_pref TEXT NOT NULL DEFAULT 'both',
    affinity_cat REAL NOT NULL DEFAULT 0.5,
    affinity_dog REAL NOT NULL DEFAULT 0.5,
    capacity_rm REAL NOT NULL DEFAULT 60,
    avg_gift_rm REAL NOT NULL DEFAULT 30,
    donations_12m INTEGER NOT NULL DEFAULT 2,
    days_since_last_gift REAL NOT NULL DEFAULT 90,
    email_engagement REAL NOT NULL DEFAULT 0.6,
    whatsapp_opt_in INTEGER NOT NULL DEFAULT 1,
    preferred_channel TEXT NOT NULL DEFAULT 'whatsapp',
    is_recurring INTEGER NOT NULL DEFAULT 0,
    theme_pref TEXT NOT NULL DEFAULT 'medical',
    age_group TEXT NOT NULL DEFAULT '25-34',
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS donations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_no TEXT NOT NULL UNIQUE,
    campaign_id TEXT NOT NULL,
    donor_id TEXT NOT NULL,
    donor_name TEXT NOT NULL,
    amount REAL NOT NULL,
    tip_amount REAL NOT NULL DEFAULT 0,
    total_charged REAL NOT NULL,
    match_amount REAL NOT NULL DEFAULT 0,
    method TEXT NOT NULL DEFAULT 'fpx',
    source TEXT NOT NULL DEFAULT 'donor',
    status TEXT NOT NULL DEFAULT 'simulated_paid',
    idempotency_key TEXT UNIQUE,
    message TEXT NOT NULL DEFAULT '',
    impact_json TEXT NOT NULL DEFAULT '{}',
    is_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS engagements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id TEXT NOT NULL,
    donor_name TEXT NOT NULL,
    campaign_id TEXT NOT NULL,
    action_type TEXT NOT NULL,
    sponsor_name TEXT NOT NULL,
    sponsor_amount REAL NOT NULL,
    risk_score REAL NOT NULL,
    verified INTEGER NOT NULL,
    signals TEXT NOT NULL DEFAULT '[]',
    features TEXT NOT NULL DEFAULT '{}',
    is_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    amount REAL NOT NULL,
    note TEXT NOT NULL,
    ref TEXT NOT NULL DEFAULT '',
    is_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_donations_campaign ON donations(campaign_id);
CREATE INDEX IF NOT EXISTS idx_donations_created ON donations(created_at);
CREATE INDEX IF NOT EXISTS idx_engagements_campaign ON engagements(campaign_id);
CREATE INDEX IF NOT EXISTS idx_ledger_campaign ON ledger(campaign_id);
"""


_keeper: sqlite3.Connection | None = None


def keep_alive() -> None:
    """Hold one connection open for the process lifetime.

    When the *last* connection to a WAL database closes, SQLite checkpoints and
    deletes the -wal/-shm files. Under concurrent requests that race can surface
    on Windows as a transient ``SQLITE_READONLY`` on the next ``BEGIN``. Keeping
    one idle connection open removes the race and avoids re-creating WAL files
    on every request.
    """
    global _keeper
    if _keeper is None:
        conn = get_conn()
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("SELECT 1").fetchone()
        _keeper = conn


def close_keeper() -> None:
    global _keeper
    if _keeper is not None:
        try:
            _keeper.close()
        finally:
            _keeper = None


def get_conn() -> sqlite3.Connection:
    path = config.get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    conn = get_conn()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def get_meta(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
