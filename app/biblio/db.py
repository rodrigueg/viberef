"""SQLite storage (standard library only)."""
import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    full_name     TEXT NOT NULL DEFAULT '',
    email         TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    active        INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS refs (
    id          INTEGER PRIMARY KEY,
    citekey     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    entry_type  TEXT NOT NULL,
    fields      TEXT NOT NULL,              -- JSON object: BibTeX field -> raw value
    title       TEXT NOT NULL DEFAULT '',   -- plain text copies for listing / search
    authors     TEXT NOT NULL DEFAULT '',
    year        TEXT NOT NULL DEFAULT '',
    venue       TEXT NOT NULL DEFAULT '',
    doi         TEXT NOT NULL DEFAULT '',
    owner_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    pdf_size    INTEGER,                    -- NULL = no PDF
    pdf_name    TEXT,                       -- original name of the uploaded file
    pdf_file    TEXT,                       -- file name in <references>/pdf/
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS ref_tags (
    ref_id  INTEGER NOT NULL REFERENCES refs(id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (ref_id, tag_id)
);
CREATE INDEX IF NOT EXISTS idx_ref_tags_tag ON ref_tags(tag_id);

-- access given by an administrator: user may read (or read + edit) every reference carrying the tag
CREATE TABLE IF NOT EXISTS grants (
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tag_id   INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    level    TEXT NOT NULL CHECK (level IN ('read', 'write')),
    PRIMARY KEY (user_id, tag_id)
);
CREATE INDEX IF NOT EXISTS idx_grants_tag ON grants(tag_id);

-- "read" checkbox: personal to each user
CREATE TABLE IF NOT EXISTS reads (
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ref_id   INTEGER NOT NULL REFERENCES refs(id) ON DELETE CASCADE,
    read_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, ref_id)
);
CREATE INDEX IF NOT EXISTS idx_reads_ref ON reads(ref_id);
"""

_lock = threading.Lock()


def connect() -> sqlite3.Connection:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path, timeout=15, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def init() -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    # first versions used biblio.sqlite: rename it (with its WAL files) once
    old = settings.data_dir / "biblio.sqlite"
    if old.exists() and not settings.db_path.exists():
        for suffix in ("", "-wal", "-shm"):
            src = settings.data_dir / ("biblio.sqlite" + suffix)
            if src.exists():
                src.rename(settings.data_dir / ("viberef.sqlite" + suffix))
    with _lock:
        conn = connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            migrate(conn)
        finally:
            conn.close()


def migrate(conn: sqlite3.Connection) -> None:
    """Columns added after the first version."""
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(refs)")}
    if "pdf_file" not in columns:
        conn.execute("ALTER TABLE refs ADD COLUMN pdf_file TEXT")


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE ... COMMIT (rollback on error)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def get_conn() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
