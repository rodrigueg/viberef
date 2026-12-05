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

-- groups of accounts: a tag given to a group gives access to all its members
CREATE TABLE IF NOT EXISTS groups (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS group_members (
    group_id  INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (group_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_group_members_user ON group_members(user_id);
CREATE TABLE IF NOT EXISTS group_grants (
    group_id  INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    tag_id    INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    level     TEXT NOT NULL CHECK (level IN ('read', 'write')),
    PRIMARY KEY (group_id, tag_id)
);
CREATE INDEX IF NOT EXISTS idx_group_grants_tag ON group_grants(tag_id);

-- tag managers: may give / remove access to their tag themselves (and can edit its references)
CREATE TABLE IF NOT EXISTS tag_managers (
    tag_id   INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (tag_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_tag_managers_user ON tag_managers(user_id);

-- discussion on a reference: shared comments, or private notes (visible to their author only)
CREATE TABLE IF NOT EXISTS comments (
    id          INTEGER PRIMARY KEY,
    ref_id      INTEGER NOT NULL REFERENCES refs(id) ON DELETE CASCADE,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    private     INTEGER NOT NULL DEFAULT 0,
    body        TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_comments_ref ON comments(ref_id);

-- what happened to the references (for the "news" bell); old events are pruned
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY,
    ref_id      INTEGER NOT NULL REFERENCES refs(id) ON DELETE CASCADE,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    kind        TEXT NOT NULL,            -- added | edited | tags | pdf | comment
    detail      TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
CREATE INDEX IF NOT EXISTS idx_events_ref ON events(ref_id);

-- secret links to a .bib export that stays up to date (for Overleaf, JabRef, LaTeX builds…)
CREATE TABLE IF NOT EXISTS export_links (
    id            INTEGER PRIMARY KEY,
    token         TEXT NOT NULL UNIQUE,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT NOT NULL DEFAULT '',
    tags          TEXT NOT NULL DEFAULT '[]',   -- JSON list; empty = every reference the creator can see
    match         TEXT NOT NULL DEFAULT 'any' CHECK (match IN ('any', 'all')),
    expires_at    TEXT,                         -- NULL = permanent
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    last_used_at  TEXT
);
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
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
    if "news_seen_at" not in columns:
        # last time the user opened the news: events after it are "new" (existing users start now)
        conn.execute("ALTER TABLE users ADD COLUMN news_seen_at TEXT")
        conn.execute("UPDATE users SET news_seen_at = datetime('now')")
    if "news_cleared_at" not in columns:
        # notifications before this date were deleted by the user
        conn.execute("ALTER TABLE users ADD COLUMN news_cleared_at TEXT")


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
