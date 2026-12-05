"""VibeRef: shared bibliography with tags, PDFs and tag based access rights."""
import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import tempfile
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import access, bibtex, db, lookup, security, storage
from .i18n import current_lang, pick_lang, t
from .config import settings

log = logging.getLogger("viberef")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
COOKIE = "viberef_session"
USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,31}$")
TAG_RE = re.compile(r"^[^,\x00-\x1f]{1,50}$")
MIN_PASSWORD = 8
MAX_BIB_BYTES = 20 * 1024 * 1024

@asynccontextmanager
async def lifespan(_app):
    check_folders()
    db.init()
    storage.init()
    conn = db.connect()
    try:
        bootstrap_admin(conn)
        migrate_groups_field(conn)
        storage.migrate_old_pdfs(conn)
    finally:
        conn.close()
    storage.flush_library()
    yield


app = FastAPI(title="VibeRef", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
              lifespan=lifespan)


# ======================================================================= setup


def check_folders() -> None:
    """Stop with a clear message when a mapped folder cannot be written (wrong owner on the host)."""
    for folder in (settings.data_dir, settings.references_dir):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            probe = folder / ".write-test"
            probe.write_text("ok")
            probe.unlink()
        except OSError as exc:
            uid, gid = os.getuid(), os.getgid()
            log.error("Cannot write in %s (%s). The app runs as %d:%d: on the host, run "
                      "`sudo chown -R %d:%d <folder>` on the folder mapped to %s, or set PUID/PGID.",
                      folder, exc.strerror or exc, uid, gid, uid, gid, folder)
            raise SystemExit(1) from None


def migrate_groups_field(conn: sqlite3.Connection) -> None:
    """References imported before groups <-> tags: move their `groups` field into tags (once)."""
    rows = conn.execute("SELECT id, fields FROM refs WHERE fields LIKE '%\"groups\"%'").fetchall()
    moved = 0
    with db.transaction(conn):
        for r in rows:
            fields = json.loads(r["fields"])
            if "groups" not in fields:
                continue
            names = groups_to_tags(fields.pop("groups"))
            for tid in tag_ids(conn, names):
                conn.execute("INSERT OR IGNORE INTO ref_tags (ref_id, tag_id) VALUES (?, ?)", (r["id"], tid))
            conn.execute("UPDATE refs SET fields = ? WHERE id = ?", (json.dumps(fields, ensure_ascii=False), r["id"]))
            moved += 1
    if moved:
        log.info("groups field -> tags: %d reference(s)", moved)


def bootstrap_admin(conn: sqlite3.Connection) -> None:
    """Make sure an administrator exists."""
    admins = [r["username"] for r in conn.execute("SELECT username FROM users WHERE role = 'admin' AND active = 1 ORDER BY username")]
    if admins:
        # the generated password is only printed once, when the first admin is created
        log.info("Admin account(s): %s. Lost password? Run: docker compose exec viberef python -m biblio.reset_password %s",
                 ", ".join(admins), admins[0])
        return
    username = settings.admin_user
    password = settings.admin_password
    generated = False
    if not password:
        password = secrets.token_urlsafe(12)
        generated = True
    existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        conn.execute("UPDATE users SET role = 'admin', active = 1, password_hash = ? WHERE id = ?",
                     (security.hash_password(password), existing["id"]))
    else:
        conn.execute("INSERT INTO users (username, full_name, password_hash, role) VALUES (?, 'Administrateur', ?, 'admin')",
                     (username, security.hash_password(password)))
    if generated:
        log.warning("=" * 70)
        log.warning("Admin account created: %s / %s", username, password)
        log.warning("Change this password after the first login (\"My account\" menu).")
        log.warning("=" * 70)
    else:
        log.info("Admin account ready: %s", username)


@app.middleware("http")
async def csrf_and_headers(request: Request, call_next):
    current_lang.set(pick_lang(request.headers.get("x-lang"), request.headers.get("accept-language")))
    # API calls that change something must come from our page (custom header => no cross-site form/POST)
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("x-requested-with") != "viberef":
            return JSONResponse({"detail": t("csrf_missing")}, status_code=403)
    response = await call_next(request)
    # references changed -> refresh references/library.bib a moment later
    if request.method not in ("GET", "HEAD", "OPTIONS") and response.status_code < 400 \
            and request.url.path.startswith(("/api/refs", "/api/admin/tags")):
        storage.schedule_library_write()
    # the browser must check for a newer version of the page files at each load (304 if unchanged),
    # otherwise an old style.css can be mixed with a new app.js after an update
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


# ======================================================================= helpers

def error(status: int, message_key: str, /, **kwargs) -> HTTPException:
    """HTTP error with a message translated in the language of the request ("raw" = text already built)."""
    message = kwargs["text"] if message_key == "raw" else t(message_key, **kwargs)
    return HTTPException(status_code=status, detail=message)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def current_user(request: Request, conn: sqlite3.Connection = Depends(db.get_conn)) -> sqlite3.Row:
    token = request.cookies.get(COOKIE)
    if not token:
        raise error(401, "not_logged_in")
    row = conn.execute(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at > ? AND u.active = 1""",
        (security.token_hash(token), now_iso())).fetchone()
    if row is None:
        raise error(401, "session_expired")
    return row


def admin_user(user: sqlite3.Row = Depends(current_user)) -> sqlite3.Row:
    if not access.is_admin(user):
        raise error(403, "admin_only")
    return user


def user_json(u: sqlite3.Row) -> Dict:
    return {"id": u["id"], "username": u["username"], "full_name": u["full_name"], "email": u["email"],
            "role": u["role"], "active": bool(u["active"])}


def normalize_tag(name: str) -> str:
    tag = re.sub(r"\s+", " ", (name or "").strip()).lower()
    if not TAG_RE.match(tag):
        raise error(400, "tag_invalid", name=name)
    return tag


def normalize_tags(names: Optional[List[str]]) -> List[str]:
    result: List[str] = []
    for n in names or []:
        for part in str(n).split(","):
            if part.strip():
                t = normalize_tag(part)
                if t not in result:
                    result.append(t)
    return result


def tag_ids(conn: sqlite3.Connection, names: List[str]) -> List[int]:
    ids = []
    for name in names:
        conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
        ids.append(conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()["id"])
    return ids


def set_ref_tags(conn: sqlite3.Connection, ref_id: int, names: List[str]) -> None:
    conn.execute("DELETE FROM ref_tags WHERE ref_id = ?", (ref_id,))
    for tid in tag_ids(conn, names):
        conn.execute("INSERT OR IGNORE INTO ref_tags (ref_id, tag_id) VALUES (?, ?)", (ref_id, tid))


def tags_of(conn: sqlite3.Connection, ref_ids: List[int]) -> Dict[int, List[str]]:
    result: Dict[int, List[str]] = {i: [] for i in ref_ids}
    if not ref_ids:
        return result
    for chunk_start in range(0, len(ref_ids), 500):
        chunk = ref_ids[chunk_start:chunk_start + 500]
        marks = ",".join("?" * len(chunk))
        for row in conn.execute(f"""SELECT rt.ref_id, t.name FROM ref_tags rt JOIN tags t ON t.id = rt.tag_id
                                     WHERE rt.ref_id IN ({marks}) ORDER BY t.name""", chunk):
            result[row["ref_id"]].append(row["name"])
    return result


def require_level(conn: sqlite3.Connection, user: sqlite3.Row, ref_id: int, needed: int) -> int:
    lvl = access.level(conn, user, ref_id)
    if lvl == access.NONE:
        raise error(404, "ref_not_found")  # do not reveal hidden references
    if lvl < needed:
        raise error(403, "ref_forbidden")
    return lvl


def log_event(conn: sqlite3.Connection, ref_id: int, user_id: Optional[int], kind: str, detail: str = "") -> None:
    """Remember what happened to a reference, for the news of the other users."""
    conn.execute("INSERT INTO events (ref_id, user_id, kind, detail) VALUES (?, ?, ?, ?)",
                 (ref_id, user_id, kind, detail[:200]))


def tags_change_detail(before: List[str], after: List[str]) -> str:
    """'+a +b −c' for the news."""
    return " ".join([f"+{x}" for x in after if x not in before] + [f"−{x}" for x in before if x not in after])


def key_suffix(n: int) -> str:
    """1 -> a, 26 -> z, 27 -> aa, 28 -> ab… (like JabRef)"""
    out = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        out = chr(97 + r) + out
    return out


def unique_citekey(conn: sqlite3.Connection, key: str, exclude_id: Optional[int] = None) -> str:
    """The key if free, otherwise key + a, b, c… (Dupont2020, Dupont2020a, Dupont2020b)."""
    candidate, n = key, 0
    while True:
        row = conn.execute("SELECT id FROM refs WHERE citekey = ?", (candidate,)).fetchone()
        if row is None or row["id"] == exclude_id:
            return candidate
        n += 1
        candidate = key + key_suffix(n)




def ref_link(doi: str, fields: Dict) -> Optional[str]:
    """Link shown in the list: the DOI if any, otherwise the url field (http/https only)."""
    if doi:
        return "https://doi.org/" + doi
    url = (fields.get("url") or "").strip()
    return url if re.match(r"^https?://", url, re.IGNORECASE) else None


def ref_row_json(r: sqlite3.Row, tags: List[str], lvl: int) -> Dict:
    return {
        "id": r["id"], "citekey": r["citekey"], "type": r["entry_type"], "title": r["title"],
        "authors": r["authors"], "year": r["year"], "venue": r["venue"], "doi": r["doi"],
        "has_pdf": r["pdf_size"] is not None, "tags": tags, "access": access.name(lvl),
        "link": ref_link(r["doi"], json.loads(r["fields"])), "link_kind": "doi" if r["doi"] else "url",
        "owner": r["owner_name"] if "owner_name" in r.keys() else None,
        "read": bool(r["is_read"]) if "is_read" in r.keys() else False,
        "created_at": r["created_at"], "updated_at": r["updated_at"],
    }


def groups_to_tags(value: Optional[str]) -> List[str]:
    """JabRef style `groups = {a, b}` -> normalized tags (invalid names are dropped)."""
    result: List[str] = []
    for part in (value or "").split(","):
        tag = re.sub(r"\s+", " ", bibtex.latex_to_text(part).strip()).lower()
        if tag and TAG_RE.match(tag) and tag not in result:
            result.append(tag)
    return result


def insert_entry(conn: sqlite3.Connection, entry: Dict, owner_id: int, tags: List[str]) -> Dict:
    bibtex.validate_entry(entry)
    # tags come from the `groups` field of the entry (JabRef) plus the ones chosen for the import
    groups = groups_to_tags(entry["fields"].pop("groups", None))
    tags = list(dict.fromkeys(list(tags) + groups))
    key = unique_citekey(conn, entry["key"])
    s = bibtex.summary(entry["fields"])
    cur = conn.execute(
        """INSERT INTO refs (citekey, entry_type, fields, title, authors, year, venue, doi, owner_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (key, entry["type"], json.dumps(entry["fields"], ensure_ascii=False), s["title"], s["authors"],
         s["year"], s["venue"], s["doi"], owner_id))
    ref_id = cur.lastrowid
    if tags:
        set_ref_tags(conn, ref_id, tags)
    return {"id": ref_id, "citekey": key, "original_key": entry["key"], "renamed": key != entry["key"]}


def import_entries(conn: sqlite3.Connection, user: sqlite3.Row, entries: List[Dict], tags: List[str],
                   skip_duplicates: bool) -> Dict:
    created, skipped, errors = [], [], []
    with db.transaction(conn):
        for entry in entries:
            try:
                bibtex.validate_entry(entry)
                if skip_duplicates:
                    doi = bibtex.summary(entry["fields"])["doi"]
                    if doi:
                        dup = conn.execute(
                            f"SELECT r.id, r.citekey FROM refs r WHERE lower(r.doi) = lower(:doi) AND {access.visible_refs_sql(user)}",
                            {"doi": doi, "uid": user["id"]}).fetchone()
                        if dup:
                            skipped.append({"key": entry["key"], "reason": t("duplicate_doi", key=dup["citekey"]), "id": dup["id"],
                                        "citekey": dup["citekey"]})
                            continue
                item = insert_entry(conn, entry, user["id"], tags)
                log_event(conn, item["id"], user["id"], "added", " ".join(f"+{x}" for x in tags))
                created.append(item)
            except bibtex.BibTeXError as exc:
                errors.append({"key": entry.get("key", "?"), "reason": str(exc)})
    return {"created": created, "skipped": skipped, "errors": errors}


# ========================================================================= auth

class LoginIn(BaseModel):
    username: str
    password: str


class RegisterIn(BaseModel):
    username: str
    password: str
    full_name: str = ""
    email: str = ""


class PasswordIn(BaseModel):
    current: str
    new: str


def open_session(conn: sqlite3.Connection, response: Response, user_id: int) -> None:
    token = security.new_token()
    expires = datetime.now(timezone.utc) + timedelta(days=settings.session_days)
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now_iso(),))
    conn.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                 (security.token_hash(token), user_id, expires.strftime("%Y-%m-%d %H:%M:%S")))
    response.set_cookie(COOKIE, token, max_age=settings.session_days * 86400, httponly=True,
                        samesite="lax", secure=settings.secure_cookies, path="/")


@app.get("/api/config")
def get_config():
    return {"allow_registration": settings.allow_registration, "doi_lookup": settings.doi_lookup,
            "max_pdf_mb": settings.max_pdf_mb, "min_password": MIN_PASSWORD}


@app.post("/api/login")
def login(body: LoginIn, request: Request, response: Response, conn: sqlite3.Connection = Depends(db.get_conn)):
    key = (request.client.host if request.client else "?", body.username.lower())
    if security.throttle.blocked(key):
        raise error(429, "too_many_attempts")
    user = conn.execute("SELECT * FROM users WHERE username = ?", (body.username.strip(),)).fetchone()
    ok = security.verify_password(body.password, user["password_hash"] if user else security.DUMMY_HASH)
    if not user or not ok or not user["active"]:
        security.throttle.failed(key)
        raise error(401, "bad_credentials")
    security.throttle.reset(key)
    open_session(conn, response, user["id"])
    return user_json(user)


@app.post("/api/logout")
def logout(request: Request, response: Response, conn: sqlite3.Connection = Depends(db.get_conn)):
    token = request.cookies.get(COOKIE)
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (security.token_hash(token),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.post("/api/register")
def register(body: RegisterIn, response: Response, conn: sqlite3.Connection = Depends(db.get_conn)):
    if not settings.allow_registration:
        raise error(403, "registration_closed")
    check_new_user(body.username, body.password)
    try:
        cur = conn.execute("INSERT INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, 'user')",
                           (body.username.strip(), body.full_name.strip(), body.email.strip(),
                            security.hash_password(body.password)))
    except sqlite3.IntegrityError:
        raise error(409, "username_taken")
    open_session(conn, response, cur.lastrowid)
    return user_json(conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


def check_new_user(username: str, password: str) -> None:
    if not USERNAME_RE.match(username.strip()):
        raise error(400, "username_invalid")
    if len(password) < MIN_PASSWORD:
        raise error(400, "password_too_short", n=MIN_PASSWORD)


@app.get("/api/me")
def me(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    uid = {"uid": user["id"]}
    grants = conn.execute(f"""SELECT t.name, u.lvl FROM ({access.USER_TAGS_SQL}) u JOIN tags t ON t.id = u.tag_id
                               ORDER BY t.name""", uid).fetchall()
    data = user_json(user)
    data["grants"] = [{"tag": g["name"], "level": "write" if g["lvl"] >= 2 else "read"} for g in grants]
    data["groups"] = [r["name"] for r in conn.execute(
        "SELECT g.name FROM groups g JOIN group_members m ON m.group_id = g.id WHERE m.user_id = :uid ORDER BY g.name", uid)]
    data["managed_tags"] = [r["name"] for r in conn.execute(
        "SELECT t.name FROM tag_managers m JOIN tags t ON t.id = m.tag_id WHERE m.user_id = :uid ORDER BY t.name", uid)]
    return data


@app.put("/api/me/password")
def change_my_password(body: PasswordIn, request: Request, user: sqlite3.Row = Depends(current_user),
                       conn: sqlite3.Connection = Depends(db.get_conn)):
    if not security.verify_password(body.current, user["password_hash"]):
        raise error(400, "current_password_wrong")
    if len(body.new) < MIN_PASSWORD:
        raise error(400, "password_too_short", n=MIN_PASSWORD)
    token_hash = security.token_hash(request.cookies.get(COOKIE, ""))
    with db.transaction(conn):
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (security.hash_password(body.new), user["id"]))
        # log out the other sessions
        conn.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?", (user["id"], token_hash))
    return {"ok": True}


# =================================================================== references

class TagsIn(BaseModel):
    tags: List[str] = Field(default_factory=list)


class BibtexIn(BaseModel):
    bibtex: str


class TextImportIn(BaseModel):
    bibtex: str
    tags: List[str] = Field(default_factory=list)
    skip_duplicates: bool = True


class DoiIn(BaseModel):
    doi: str
    tags: List[str] = Field(default_factory=list)


class BulkTagsIn(BaseModel):
    ids: List[int]
    add: List[str] = Field(default_factory=list)
    remove: List[str] = Field(default_factory=list)


class IdsIn(BaseModel):
    ids: List[int]
    include_crossrefs: bool = True


@app.get("/api/refs")
def list_refs(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    rows = conn.execute(
        f"""SELECT r.*, u.username AS owner_name, {access.level_sql(user)} AS lvl,
                   EXISTS (SELECT 1 FROM reads rd WHERE rd.ref_id = r.id AND rd.user_id = :uid) AS is_read
              FROM refs r LEFT JOIN users u ON u.id = r.owner_id
             WHERE {access.visible_refs_sql(user)}
             ORDER BY r.created_at DESC, r.id DESC""", {"uid": user["id"]}).fetchall()
    tags = tags_of(conn, [r["id"] for r in rows])
    return [ref_row_json(r, tags[r["id"]], r["lvl"]) for r in rows]


@app.get("/api/refs/by-key/{citekey:path}")
def get_ref_by_key(citekey: str, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Same as /api/refs/{id}, by BibTeX key (case-insensitive). Used for the page URLs (#/ref/<key>)."""
    row = conn.execute("SELECT id FROM refs WHERE citekey = ?", (citekey,)).fetchone()
    if row is None:
        raise error(404, "ref_not_found")
    return get_ref(row["id"], user, conn)


@app.get("/api/refs/{ref_id}")
def get_ref(ref_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    lvl = require_level(conn, user, ref_id, access.READ)
    r = conn.execute("""SELECT r.*, u.username AS owner_name,
                               EXISTS (SELECT 1 FROM reads rd WHERE rd.ref_id = r.id AND rd.user_id = :uid) AS is_read
                          FROM refs r LEFT JOIN users u ON u.id = r.owner_id WHERE r.id = :rid""",
                     {"rid": ref_id, "uid": user["id"]}).fetchone()
    fields = json.loads(r["fields"])
    tags = tags_of(conn, [ref_id])[ref_id]
    data = ref_row_json(r, tags, lvl)
    data["fields"] = fields
    data["bibtex"] = bibtex.format_entry(r["entry_type"], r["citekey"], storage.with_groups(fields, tags))
    data["pdf_size"] = r["pdf_size"]
    data["pdf_name"] = r["pdf_name"]
    data["can_edit"] = lvl >= access.WRITE
    data["can_delete"] = lvl >= access.OWNER
    return data


@app.post("/api/refs/import")
async def import_file(file: UploadFile = File(...), tags: str = Form(""), skip_duplicates: bool = Form(True),
                      user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    raw = await file.read(MAX_BIB_BYTES + 1)
    if len(raw) > MAX_BIB_BYTES:
        raise error(413, "bib_too_big")
    text = raw.decode("utf-8-sig", errors="replace")
    return do_import(conn, user, text, normalize_tags([tags]), skip_duplicates)


@app.post("/api/refs/import-text")
def import_text(body: TextImportIn, user: sqlite3.Row = Depends(current_user),
                conn: sqlite3.Connection = Depends(db.get_conn)):
    return do_import(conn, user, body.bibtex, normalize_tags(body.tags), body.skip_duplicates)


def do_import(conn, user, text: str, tags: List[str], skip_duplicates: bool) -> Dict:
    try:
        entries = bibtex.parse(text)
    except bibtex.BibTeXError as exc:
        raise error(400, "raw", text=str(exc))
    if not entries:
        raise error(400, "no_entries")
    return import_entries(conn, user, entries, tags, skip_duplicates)


class IdentifierIn(BaseModel):
    id: str
    tags: List[str] = Field(default_factory=list)


ID_FIELDS = {"arxiv": "eprint", "pmid": "pmid", "isbn": "isbn"}


@app.post("/api/refs/identifier")
def import_identifier(body: IdentifierIn, user: sqlite3.Row = Depends(current_user),
                      conn: sqlite3.Connection = Depends(db.get_conn)):
    """Add a reference from a DOI, an arXiv identifier, a PubMed ID or an ISBN (looked up online)."""
    if not settings.doi_lookup:
        raise error(403, "doi_disabled")
    try:
        kind, value = lookup.detect(body.id)
        # already in the library (same arXiv id / PMID / ISBN)? the DOI check is done by import_entries
        if kind in ID_FIELDS:
            dup = conn.execute(
                f"""SELECT r.id, r.citekey FROM refs r
                     WHERE lower(replace(json_extract(r.fields, '$.{ID_FIELDS[kind]}'), '-', '')) = lower(:v)
                       AND {access.visible_refs_sql(user)}""", {"v": value, "uid": user["id"]}).fetchone()
            if dup:
                return {"created": [], "errors": [], "kind": kind,
                        "skipped": [{"key": value, "reason": t("duplicate_id", key=dup["citekey"]), "id": dup["id"], "citekey": dup["citekey"]}]}
        entry = lookup.fetch(kind, value)
    except lookup.LookupError_ as exc:
        raise error(exc.status, exc.message_key, **exc.kwargs)
    # key like JabRef: first author's last name + year (Dupont2020), then Dupont2020a, b… if taken
    entry["key"] = bibtex.generate_key(entry["fields"]) or re.sub(r"[^\w:.-]", "", entry.get("key") or "") or "ref"
    result = import_entries(conn, user, [entry], normalize_tags(body.tags), skip_duplicates=True)
    result["kind"] = kind
    return result


@app.post("/api/refs/doi")
def import_doi(body: DoiIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Kept for scripts: same as /api/refs/identifier."""
    return import_identifier(IdentifierIn(id=body.doi, tags=body.tags), user, conn)


@app.put("/api/refs/{ref_id}/bibtex")
def update_bibtex(ref_id: int, body: BibtexIn, user: sqlite3.Row = Depends(current_user),
                  conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.WRITE)
    try:
        entries = bibtex.parse(body.bibtex)
        if len(entries) != 1:
            raise bibtex.BibTeXError("one_entry_required")
        entry = entries[0]
        bibtex.validate_entry(entry)
    except bibtex.BibTeXError as exc:
        raise error(400, "raw", text=str(exc))
    with db.transaction(conn):
        clash = conn.execute("SELECT id FROM refs WHERE citekey = ? AND id != ?", (entry["key"], ref_id)).fetchone()
        if clash:
            raise error(409, "key_taken", key=entry["key"])
        # `groups` present in the edited text = new tag list (absent = tags unchanged)
        if "groups" in entry["fields"]:
            set_ref_tags(conn, ref_id, groups_to_tags(entry["fields"].pop("groups")))
        s = bibtex.summary(entry["fields"])
        conn.execute("""UPDATE refs SET citekey = ?, entry_type = ?, fields = ?, title = ?, authors = ?, year = ?,
                               venue = ?, doi = ?, updated_at = datetime('now') WHERE id = ?""",
                     (entry["key"], entry["type"], json.dumps(entry["fields"], ensure_ascii=False), s["title"],
                      s["authors"], s["year"], s["venue"], s["doi"], ref_id))
    # the PDF file is named after the key: follow a key change
    storage.rename_pdf(conn, ref_id, entry["key"])
    log_event(conn, ref_id, user["id"], "edited")
    return get_ref(ref_id, user, conn)


@app.put("/api/refs/{ref_id}/tags")
def update_tags(ref_id: int, body: TagsIn, user: sqlite3.Row = Depends(current_user),
                conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.WRITE)
    names = normalize_tags(body.tags)
    before = tags_of(conn, [ref_id])[ref_id]
    with db.transaction(conn):
        set_ref_tags(conn, ref_id, names)
        conn.execute("UPDATE refs SET updated_at = datetime('now') WHERE id = ?", (ref_id,))
        detail = tags_change_detail(before, names)
        if detail:
            log_event(conn, ref_id, user["id"], "tags", detail)
    return {"tags": tags_of(conn, [ref_id])[ref_id]}


@app.post("/api/refs/bulk-tags")
def bulk_tags(body: BulkTagsIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    add, remove = normalize_tags(body.add), normalize_tags(body.remove)
    changed, refused = 0, 0
    with db.transaction(conn):
        add_ids = tag_ids(conn, add)
        remove_ids = [r["id"] for n in remove for r in conn.execute("SELECT id FROM tags WHERE name = ?", (n,))]
        for ref_id in dict.fromkeys(body.ids):
            if access.level(conn, user, ref_id) < access.WRITE:
                refused += 1
                continue
            before = tags_of(conn, [ref_id])[ref_id]
            for tid in add_ids:
                conn.execute("INSERT OR IGNORE INTO ref_tags (ref_id, tag_id) VALUES (?, ?)", (ref_id, tid))
            for tid in remove_ids:
                conn.execute("DELETE FROM ref_tags WHERE ref_id = ? AND tag_id = ?", (ref_id, tid))
            detail = tags_change_detail(before, tags_of(conn, [ref_id])[ref_id])
            if detail:
                log_event(conn, ref_id, user["id"], "tags", detail)
            changed += 1
    return {"changed": changed, "refused": refused}


class ReadIn(BaseModel):
    read: bool


@app.put("/api/refs/{ref_id}/read")
def set_read(ref_id: int, body: ReadIn, user: sqlite3.Row = Depends(current_user),
             conn: sqlite3.Connection = Depends(db.get_conn)):
    """Mark read / unread for the current user only (read access is enough)."""
    require_level(conn, user, ref_id, access.READ)
    if body.read:
        conn.execute("INSERT OR IGNORE INTO reads (user_id, ref_id) VALUES (?, ?)", (user["id"], ref_id))
    else:
        conn.execute("DELETE FROM reads WHERE user_id = ? AND ref_id = ?", (user["id"], ref_id))
    return {"read": body.read}


class BulkReadIn(BaseModel):
    ids: List[int]
    read: bool


@app.post("/api/refs/bulk-read")
def bulk_read(body: BulkReadIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Mark several references read / unread for the current user (only the visible ones)."""
    changed = 0
    with db.transaction(conn):
        for ref_id in dict.fromkeys(body.ids):
            if access.level(conn, user, ref_id) == access.NONE:
                continue
            if body.read:
                conn.execute("INSERT OR IGNORE INTO reads (user_id, ref_id) VALUES (?, ?)", (user["id"], ref_id))
            else:
                conn.execute("DELETE FROM reads WHERE user_id = ? AND ref_id = ?", (user["id"], ref_id))
            changed += 1
    return {"changed": changed}


@app.post("/api/refs/bulk-delete")
def bulk_delete(body: IdsIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Delete several references (only those the user created, or all for an admin)."""
    deleted, refused = [], 0
    with db.transaction(conn):
        for ref_id in dict.fromkeys(body.ids):
            if access.level(conn, user, ref_id) < access.OWNER:
                refused += 1
                continue
            row = conn.execute("SELECT pdf_file FROM refs WHERE id = ?", (ref_id,)).fetchone()
            conn.execute("DELETE FROM refs WHERE id = ?", (ref_id,))
            deleted.append((ref_id, row["pdf_file"] if row else None))
    for _, pdf_file in deleted:
        storage.remove_pdf_file(pdf_file)
    deleted = [ref_id for ref_id, _ in deleted]
    return {"deleted": len(deleted), "refused": refused, "ids": deleted}


@app.delete("/api/refs/{ref_id}")
def delete_ref(ref_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.OWNER)
    row = conn.execute("SELECT pdf_file FROM refs WHERE id = ?", (ref_id,)).fetchone()
    conn.execute("DELETE FROM refs WHERE id = ?", (ref_id,))
    storage.remove_pdf_file(row["pdf_file"])
    return {"ok": True}


# ========================================================================= PDF

@app.get("/pdf/{name:path}")
def get_pdf_by_key(name: str, download: bool = False, user: sqlite3.Row = Depends(current_user),
                   conn: sqlite3.Connection = Depends(db.get_conn)):
    """PDF by BibTeX key, for readable addresses: /pdf/Dupont2020.pdf (the .pdf suffix is optional)."""
    candidates = [name] + ([name[:-4]] if name.lower().endswith(".pdf") else [])
    for key in candidates:
        row = conn.execute("SELECT id FROM refs WHERE citekey = ?", (key,)).fetchone()
        if row is not None:
            return get_pdf(row["id"], download, user, conn)
    raise error(404, "ref_not_found")


@app.get("/api/refs/{ref_id}/pdf")
def get_pdf(ref_id: int, download: bool = False, user: sqlite3.Row = Depends(current_user),
            conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.READ)
    r = conn.execute("SELECT citekey, pdf_size, pdf_file FROM refs WHERE id = ?", (ref_id,)).fetchone()
    path = storage.pdf_path(r)
    if path is None or not path.is_file():
        raise error(404, "pdf_not_found")
    filename = re.sub(r"[^A-Za-z0-9._-]", "_", r["citekey"]) + ".pdf"
    return FileResponse(path, media_type="application/pdf", filename=filename,
                        content_disposition_type="attachment" if download else "inline")


@app.put("/api/refs/{ref_id}/pdf")
async def upload_pdf(ref_id: int, file: UploadFile = File(...), user: sqlite3.Row = Depends(current_user),
                     conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.WRITE)
    limit = settings.max_pdf_mb * 1024 * 1024
    storage.pdf_dir().mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=storage.pdf_dir(), prefix=".", suffix=".upload")
    size, head = 0, b""
    try:
        with os.fdopen(fd, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                if len(head) < 1024:
                    head += chunk[:1024 - len(head)]
                size += len(chunk)
                if size > limit:
                    raise error(413, "pdf_too_big", mb=settings.max_pdf_mb)
                out.write(chunk)
        if b"%PDF-" not in head:
            raise error(400, "not_a_pdf")
        r = conn.execute("SELECT citekey, pdf_file FROM refs WHERE id = ?", (ref_id,)).fetchone()
        pdf_file = storage.choose_pdf_file(conn, ref_id, r["citekey"])
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, storage.pdf_dir() / pdf_file)
        if r["pdf_file"] and r["pdf_file"] != pdf_file:
            storage.remove_pdf_file(r["pdf_file"])
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    name = os.path.basename(file.filename or "document.pdf")[:200]
    conn.execute("UPDATE refs SET pdf_size = ?, pdf_name = ?, pdf_file = ?, updated_at = datetime('now') WHERE id = ?",
                 (size, name, pdf_file, ref_id))
    log_event(conn, ref_id, user["id"], "pdf")
    return {"pdf_size": size, "pdf_name": name}


@app.delete("/api/refs/{ref_id}/pdf")
def delete_pdf(ref_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    require_level(conn, user, ref_id, access.WRITE)
    row = conn.execute("SELECT pdf_file FROM refs WHERE id = ?", (ref_id,)).fetchone()
    conn.execute("UPDATE refs SET pdf_size = NULL, pdf_name = NULL, pdf_file = NULL, updated_at = datetime('now') WHERE id = ?", (ref_id,))
    storage.remove_pdf_file(row["pdf_file"])
    return {"ok": True}


# ====================================================================== export

def export_response(conn, user, ids: List[int], include_crossrefs: bool, filename: str) -> Response:
    visible = f"SELECT r.* FROM refs r WHERE r.id = :id AND {access.visible_refs_sql(user)}"
    rows, seen = [], set()
    for ref_id in dict.fromkeys(ids):
        r = conn.execute(visible, {"id": ref_id, "uid": user["id"]}).fetchone()
        if r:
            rows.append(r)
            seen.add(r["citekey"].lower())
    parents = []
    if include_crossrefs:
        queue = list(rows)
        while queue:
            fields = json.loads(queue.pop(0)["fields"])
            parent = (fields.get("crossref") or "").strip()
            if parent and parent.lower() not in seen:
                p = conn.execute(f"SELECT r.* FROM refs r WHERE r.citekey = :key AND {access.visible_refs_sql(user)}",
                                 {"key": parent, "uid": user["id"]}).fetchone()
                if p:
                    seen.add(p["citekey"].lower())
                    parents.append(p)
                    queue.append(p)
    parts = ["% " + t("export_header", date=datetime.now().strftime('%Y-%m-%d %H:%M'), n=len(rows)) + "\n"
             f"% Encoding: UTF-8"]
    all_rows = rows + parents  # crossref targets after the entries using them
    tags = tags_of(conn, [r["id"] for r in all_rows])
    for r in all_rows:
        parts.append(bibtex.format_entry(r["entry_type"], r["citekey"], storage.with_groups(json.loads(r["fields"]), tags[r["id"]])))
    content = "\n\n".join(parts) + "\n"
    return Response(content.encode("utf-8"), media_type="application/x-bibtex; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.post("/api/export")
def export_ids(body: IdsIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    return export_response(conn, user, body.ids, body.include_crossrefs, f"viberef-{datetime.now():%Y%m%d-%H%M}.bib")


@app.get("/api/export")
def export_tags(tag: List[str] = Query(default=[]), match: str = "any", user: sqlite3.Row = Depends(current_user),
                conn: sqlite3.Connection = Depends(db.get_conn)):
    """Script friendly export: /api/export?tag=a&tag=b&match=all"""
    wanted = set(normalize_tags(tag))
    refs = list_refs(user, conn)
    ids = [r["id"] for r in refs if not wanted
           or (wanted.issubset(r["tags"]) if match == "all" else wanted.intersection(r["tags"]))]
    return export_response(conn, user, ids, True, "viberef.bib")


# ======================================================================== tags

@app.get("/api/tags")
def list_tags(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Tags of the visible references (with counts) plus the tags granted to the user."""
    counts: Dict[str, int] = {}
    for row in conn.execute(f"""SELECT t.name, COUNT(*) AS n FROM refs r
                                  JOIN ref_tags rt ON rt.ref_id = r.id JOIN tags t ON t.id = rt.tag_id
                                 WHERE {access.visible_refs_sql(user)} GROUP BY t.name""", {"uid": user["id"]}):
        counts[row["name"]] = row["n"]
    extra = "SELECT name FROM tags" if access.is_admin(user) else \
        f"SELECT t.name FROM ({access.USER_TAGS_SQL}) u JOIN tags t ON t.id = u.tag_id"
    for row in conn.execute(extra, {"uid": user["id"]}):
        counts.setdefault(row["name"], 0)
    return [{"name": k, "count": counts[k]} for k in sorted(counts)]


# ======================================================================= admin

class UserIn(BaseModel):
    username: str
    password: str
    full_name: str = ""
    email: str = ""
    role: str = "user"


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    active: Optional[bool] = None
    password: Optional[str] = None


class GrantIn(BaseModel):
    user_id: Optional[int] = None
    group_id: Optional[int] = None
    tag: str
    level: str  # none | read | write


class BulkGrantIn(BaseModel):
    user_ids: List[int] = Field(default_factory=list)
    group_ids: List[int] = Field(default_factory=list)
    tags: List[str]
    level: str  # none | read | write


class TagRename(BaseModel):
    name: str


class TagCreate(BaseModel):
    name: str


def check_level(level: str) -> str:
    if level not in ("none", "read", "write"):
        raise error(400, "level_invalid")
    return level


def other_active_admins(conn, user_id: int) -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND active = 1 AND id != ?",
                        (user_id,)).fetchone()["n"]


@app.get("/api/admin/users")
def admin_list_users(_: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    users = [user_json(u) for u in conn.execute("SELECT * FROM users ORDER BY username COLLATE NOCASE")]
    grants: Dict[int, Dict[str, str]] = {}
    for g in conn.execute("SELECT g.user_id, t.name, g.level FROM grants g JOIN tags t ON t.id = g.tag_id"):
        grants.setdefault(g["user_id"], {})[g["name"]] = g["level"]
    owned = {r["owner_id"]: r["n"] for r in conn.execute("SELECT owner_id, COUNT(*) AS n FROM refs GROUP BY owner_id")}
    groups: Dict[int, List[str]] = {}
    for g in conn.execute("SELECT m.user_id, g.name FROM group_members m JOIN groups g ON g.id = m.group_id ORDER BY g.name"):
        groups.setdefault(g["user_id"], []).append(g["name"])
    for u in users:
        u["grants"] = grants.get(u["id"], {})
        u["owned_refs"] = owned.get(u["id"], 0)
        u["groups"] = groups.get(u["id"], [])
    return users


@app.post("/api/admin/users")
def admin_create_user(body: UserIn, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    check_new_user(body.username, body.password)
    if body.role not in ("admin", "user"):
        raise error(400, "role_invalid")
    try:
        cur = conn.execute("INSERT INTO users (username, full_name, email, password_hash, role) VALUES (?, ?, ?, ?, ?)",
                           (body.username.strip(), body.full_name.strip(), body.email.strip(),
                            security.hash_password(body.password), body.role))
    except sqlite3.IntegrityError:
        raise error(409, "username_taken")
    return user_json(conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())


@app.put("/api/admin/users/{user_id}")
def admin_update_user(user_id: int, body: UserUpdate, me_: sqlite3.Row = Depends(admin_user),
                      conn: sqlite3.Connection = Depends(db.get_conn)):
    u = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if u is None:
        raise error(404, "user_not_found")
    losing_admin = u["role"] == "admin" and ((body.role is not None and body.role != "admin") or body.active is False)
    if losing_admin and other_active_admins(conn, user_id) == 0:
        raise error(409, "last_admin")
    if user_id == me_["id"] and (body.active is False or (body.role is not None and body.role != "admin")):
        raise error(409, "self_demote")
    with db.transaction(conn):
        if body.full_name is not None:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (body.full_name.strip(), user_id))
        if body.email is not None:
            conn.execute("UPDATE users SET email = ? WHERE id = ?", (body.email.strip(), user_id))
        if body.role is not None:
            if body.role not in ("admin", "user"):
                raise error(400, "role_invalid")
            conn.execute("UPDATE users SET role = ? WHERE id = ?", (body.role, user_id))
        if body.active is not None:
            conn.execute("UPDATE users SET active = ? WHERE id = ?", (1 if body.active else 0, user_id))
            if not body.active:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        if body.password:
            if len(body.password) < MIN_PASSWORD:
                raise error(400, "password_too_short", n=MIN_PASSWORD)
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (security.hash_password(body.password), user_id))
            if user_id != me_["id"]:
                conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    return user_json(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(user_id: int, me_: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    if user_id == me_["id"]:
        raise error(409, "self_delete")
    u = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if u is None:
        raise error(404, "user_not_found")
    if u["role"] == "admin" and other_active_admins(conn, user_id) == 0:
        raise error(409, "last_admin")
    # references stay (owner becomes empty: visible to admins and through their tags)
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return {"ok": True}


@app.get("/api/admin/tags")
def admin_list_tags(_: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    tags = [{"id": t["id"], "name": t["name"], "refs": t["n"], "grants": {}, "group_grants": {}, "managers": []} for t in conn.execute(
        """SELECT t.id, t.name, COUNT(rt.ref_id) AS n FROM tags t LEFT JOIN ref_tags rt ON rt.tag_id = t.id
            GROUP BY t.id ORDER BY t.name""")]
    by_id = {t["id"]: t for t in tags}
    for g in conn.execute("SELECT tag_id, user_id, level FROM grants"):
        by_id[g["tag_id"]]["grants"][str(g["user_id"])] = g["level"]
    for g in conn.execute("SELECT tag_id, group_id, level FROM group_grants"):
        by_id[g["tag_id"]]["group_grants"][str(g["group_id"])] = g["level"]
    for m in conn.execute("SELECT tag_id, user_id FROM tag_managers"):
        by_id[m["tag_id"]]["managers"].append(m["user_id"])
    untagged = conn.execute("SELECT COUNT(*) AS n FROM refs r WHERE NOT EXISTS (SELECT 1 FROM ref_tags rt WHERE rt.ref_id = r.id)").fetchone()["n"]
    total = conn.execute("SELECT COUNT(*) AS n FROM refs").fetchone()["n"]
    return {"tags": tags, "untagged_refs": untagged, "total_refs": total}


@app.post("/api/admin/tags")
def admin_create_tag(body: TagCreate, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    name = normalize_tag(body.name)
    conn.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (name,))
    return {"id": conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()["id"], "name": name}


@app.put("/api/admin/tags/{tag_id}")
def admin_rename_tag(tag_id: int, body: TagRename, _: sqlite3.Row = Depends(admin_user),
                     conn: sqlite3.Connection = Depends(db.get_conn)):
    """Rename a tag; if the new name exists, both tags are merged (references and access rights)."""
    name = normalize_tag(body.name)
    with db.transaction(conn):
        if conn.execute("SELECT 1 FROM tags WHERE id = ?", (tag_id,)).fetchone() is None:
            raise error(404, "tag_not_found")
        target = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        if target is None:
            conn.execute("UPDATE tags SET name = ? WHERE id = ?", (name, tag_id))
            return {"id": tag_id, "name": name, "merged": False}
        if target["id"] == tag_id:
            return {"id": tag_id, "name": name, "merged": False}
        tid = target["id"]
        conn.execute("INSERT OR IGNORE INTO ref_tags (ref_id, tag_id) SELECT ref_id, ? FROM ref_tags WHERE tag_id = ?", (tid, tag_id))
        # keep the strongest right when both tags were granted to the same user
        for g in conn.execute("SELECT user_id, level FROM grants WHERE tag_id = ?", (tag_id,)).fetchall():
            cur = conn.execute("SELECT level FROM grants WHERE user_id = ? AND tag_id = ?", (g["user_id"], tid)).fetchone()
            if cur is None or (cur["level"] == "read" and g["level"] == "write"):
                conn.execute("INSERT OR REPLACE INTO grants (user_id, tag_id, level) VALUES (?, ?, ?)", (g["user_id"], tid, g["level"]))
        # same for the groups, and the managers of both tags manage the merged one
        for g in conn.execute("SELECT group_id, level FROM group_grants WHERE tag_id = ?", (tag_id,)).fetchall():
            cur = conn.execute("SELECT level FROM group_grants WHERE group_id = ? AND tag_id = ?", (g["group_id"], tid)).fetchone()
            if cur is None or (cur["level"] == "read" and g["level"] == "write"):
                conn.execute("INSERT OR REPLACE INTO group_grants (group_id, tag_id, level) VALUES (?, ?, ?)", (g["group_id"], tid, g["level"]))
        conn.execute("INSERT OR IGNORE INTO tag_managers (tag_id, user_id) SELECT ?, user_id FROM tag_managers WHERE tag_id = ?", (tid, tag_id))
        conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    return {"id": tid, "name": name, "merged": True}


@app.delete("/api/admin/tags/{tag_id}")
def admin_delete_tag(tag_id: int, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    return {"ok": True}


def set_grant(conn, user_id: Optional[int], tag_id: int, level: str, group_id: Optional[int] = None) -> None:
    """Give 'read' / 'write' on a tag to a user or a group, or remove it ('none')."""
    table, col, who = ("group_grants", "group_id", group_id) if group_id is not None else ("grants", "user_id", user_id)
    if level == "none":
        conn.execute(f"DELETE FROM {table} WHERE {col} = ? AND tag_id = ?", (who, tag_id))
    else:
        conn.execute(f"INSERT OR REPLACE INTO {table} ({col}, tag_id, level) VALUES (?, ?, ?)", (who, tag_id, level))


def check_grantee(conn, user_id: Optional[int], group_id: Optional[int]) -> None:
    if (user_id is None) == (group_id is None):
        raise error(400, "choose_tag_and_user")
    if user_id is not None and conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone() is None:
        raise error(404, "user_not_found")
    if group_id is not None and conn.execute("SELECT 1 FROM groups WHERE id = ?", (group_id,)).fetchone() is None:
        raise error(404, "group_not_found")


@app.put("/api/admin/grants")
def admin_set_grant(body: GrantIn, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    level = check_level(body.level)
    check_grantee(conn, body.user_id, body.group_id)
    with db.transaction(conn):
        tid = tag_ids(conn, [normalize_tag(body.tag)])[0]
        set_grant(conn, body.user_id, tid, level, body.group_id)
    return {"ok": True}


@app.post("/api/admin/grants/bulk")
def admin_bulk_grant(body: BulkGrantIn, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    level = check_level(body.level)
    names = normalize_tags(body.tags)
    if not names or not (body.user_ids or body.group_ids):
        raise error(400, "choose_tag_and_user")
    with db.transaction(conn):
        for uid in body.user_ids:
            if conn.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone() is None:
                raise error(404, "user_id_not_found", id=uid)
        for gid in body.group_ids:
            if conn.execute("SELECT 1 FROM groups WHERE id = ?", (gid,)).fetchone() is None:
                raise error(404, "group_not_found")
        for tid in tag_ids(conn, names):
            for uid in body.user_ids:
                set_grant(conn, uid, tid, level)
            for gid in body.group_ids:
                set_grant(conn, None, tid, level, gid)
    return {"ok": True, "tags": names, "users": len(body.user_ids), "groups": len(body.group_ids)}


# ============================================================ collaboration
# comments, groups, tag managers, news, export links: see collab.py
from . import collab  # noqa: E402  (imported here: it uses the helpers above)

app.include_router(collab.router)


# ====================================================================== static

@app.get("/", include_in_schema=False)
def index():
    return HTMLResponse(index_html(), headers={"Cache-Control": "no-cache"})


_index_cache: Dict[str, str] = {}


def index_html() -> str:
    """index.html with ?v=<content hash> on the CSS / JS URLs: after an update the browser
    always loads the new files instead of mixing them with old cached ones."""
    files = ("style.css", "i18n.js", "app.js")
    stamp = "".join(str((STATIC_DIR / f).stat().st_mtime_ns) for f in files)
    if _index_cache.get("stamp") != stamp:
        digest = hashlib.sha256(b"".join((STATIC_DIR / f).read_bytes() for f in files)).hexdigest()[:10]
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        for f in files:
            html = html.replace(f"/static/{f}\"", f"/static/{f}?v={digest}\"")
        _index_cache.update(stamp=stamp, html=html)
    return _index_cache["html"]


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
