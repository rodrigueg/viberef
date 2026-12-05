"""Collaboration: discussion on references, groups of accounts, tag managers, news, and .bib export links."""
import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from . import access, db
from .main import (admin_user, current_user, error, export_response, log_event, normalize_tag, normalize_tags,
                   now_iso, require_level, set_grant, check_level, check_grantee, tag_ids, list_refs)

router = APIRouter()

MAX_COMMENT = 5000
NEWS_DAYS = 60          # news older than this are not shown
EVENTS_KEEP_DAYS = 120  # and are deleted after this
GROUP_RE = re.compile(r"^[^\x00-\x1f]{1,60}$")


def user_brief(row) -> Dict:
    """What any user may see about another one: identifier and name only."""
    return {"id": row["id"], "username": row["username"], "full_name": row["full_name"]}


# ================================================================ discussion

class CommentIn(BaseModel):
    body: str
    private: bool = False


class CommentEdit(BaseModel):
    body: str


def clean_body(body: str) -> str:
    text = (body or "").replace("\r\n", "\n").strip()
    if not text:
        raise error(400, "comment_empty")
    if len(text) > MAX_COMMENT:
        raise error(400, "comment_too_long", n=MAX_COMMENT)
    return text


def comment_json(c: sqlite3.Row, user: sqlite3.Row) -> Dict:
    mine = c["user_id"] == user["id"]
    return {
        "id": c["id"], "body": c["body"], "private": bool(c["private"]),
        "author": c["username"], "author_name": c["full_name"] or c["username"] or "",
        "created_at": c["created_at"], "updated_at": c["updated_at"],
        "mine": mine, "can_edit": mine, "can_delete": mine or access.is_admin(user),
    }


COMMENT_SELECT = """SELECT c.*, u.username, u.full_name FROM comments c LEFT JOIN users u ON u.id = c.user_id"""


@router.get("/api/refs/{ref_id}/comments")
def list_comments(ref_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Shared comments of the reference, plus the private notes of the current user, oldest first."""
    require_level(conn, user, ref_id, access.READ)
    rows = conn.execute(f"""{COMMENT_SELECT} WHERE c.ref_id = :rid AND (c.private = 0 OR c.user_id = :uid)
                            ORDER BY c.created_at, c.id""", {"rid": ref_id, "uid": user["id"]}).fetchall()
    return [comment_json(c, user) for c in rows]


@router.post("/api/refs/{ref_id}/comments")
def add_comment(ref_id: int, body: CommentIn, user: sqlite3.Row = Depends(current_user),
                conn: sqlite3.Connection = Depends(db.get_conn)):
    """Anyone who can read the reference can comment on it (or keep a private note)."""
    require_level(conn, user, ref_id, access.READ)
    text = clean_body(body.body)
    with db.transaction(conn):
        cur = conn.execute("INSERT INTO comments (ref_id, user_id, private, body) VALUES (?, ?, ?, ?)",
                           (ref_id, user["id"], 1 if body.private else 0, text))
        if not body.private:
            log_event(conn, ref_id, user["id"], "comment", text.replace("\n", " ")[:120])
    return comment_json(conn.execute(f"{COMMENT_SELECT} WHERE c.id = ?", (cur.lastrowid,)).fetchone(), user)


def own_comment(conn, user, comment_id: int, for_delete: bool) -> sqlite3.Row:
    c = conn.execute("SELECT * FROM comments WHERE id = ?", (comment_id,)).fetchone()
    # a private note of someone else does not exist for you
    if c is None or (c["private"] and c["user_id"] != user["id"]):
        raise error(404, "comment_not_found")
    require_level(conn, user, c["ref_id"], access.READ)
    if c["user_id"] != user["id"] and not (for_delete and access.is_admin(user)):
        raise error(403, "comment_forbidden")
    return c


@router.put("/api/comments/{comment_id}")
def edit_comment(comment_id: int, body: CommentEdit, user: sqlite3.Row = Depends(current_user),
                 conn: sqlite3.Connection = Depends(db.get_conn)):
    own_comment(conn, user, comment_id, for_delete=False)
    conn.execute("UPDATE comments SET body = ?, updated_at = datetime('now') WHERE id = ?", (clean_body(body.body), comment_id))
    return comment_json(conn.execute(f"{COMMENT_SELECT} WHERE c.id = ?", (comment_id,)).fetchone(), user)


@router.delete("/api/comments/{comment_id}")
def delete_comment(comment_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    own_comment(conn, user, comment_id, for_delete=True)
    conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return {"ok": True}


# ==================================================================== groups

class GroupIn(BaseModel):
    name: str


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    members: Optional[List[int]] = None


def clean_group_name(name: str) -> str:
    n = re.sub(r"\s+", " ", (name or "").strip())
    if not GROUP_RE.match(n):
        raise error(400, "group_name_invalid")
    return n


@router.get("/api/admin/groups")
def admin_list_groups(_: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    groups = {g["id"]: {"id": g["id"], "name": g["name"], "members": [], "grants": {}}
              for g in conn.execute("SELECT * FROM groups ORDER BY name COLLATE NOCASE")}
    for m in conn.execute("SELECT group_id, user_id FROM group_members"):
        groups[m["group_id"]]["members"].append(m["user_id"])
    for g in conn.execute("SELECT gg.group_id, t.name, gg.level FROM group_grants gg JOIN tags t ON t.id = gg.tag_id"):
        groups[g["group_id"]]["grants"][g["name"]] = g["level"]
    return list(groups.values())


@router.post("/api/admin/groups")
def admin_create_group(body: GroupIn, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    try:
        cur = conn.execute("INSERT INTO groups (name) VALUES (?)", (clean_group_name(body.name),))
    except sqlite3.IntegrityError:
        raise error(409, "group_exists")
    return {"id": cur.lastrowid}


@router.put("/api/admin/groups/{group_id}")
def admin_update_group(group_id: int, body: GroupUpdate, _: sqlite3.Row = Depends(admin_user),
                       conn: sqlite3.Connection = Depends(db.get_conn)):
    if conn.execute("SELECT 1 FROM groups WHERE id = ?", (group_id,)).fetchone() is None:
        raise error(404, "group_not_found")
    with db.transaction(conn):
        if body.name is not None:
            try:
                conn.execute("UPDATE groups SET name = ? WHERE id = ?", (clean_group_name(body.name), group_id))
            except sqlite3.IntegrityError:
                raise error(409, "group_exists")
        if body.members is not None:
            conn.execute("DELETE FROM group_members WHERE group_id = ?", (group_id,))
            for uid in dict.fromkeys(body.members):
                if conn.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone() is None:
                    raise error(404, "user_id_not_found", id=uid)
                conn.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)", (group_id, uid))
    return {"ok": True}


@router.delete("/api/admin/groups/{group_id}")
def admin_delete_group(group_id: int, _: sqlite3.Row = Depends(admin_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    conn.execute("DELETE FROM groups WHERE id = ?", (group_id,))
    return {"ok": True}


# =============================================================== tag managers

class ManagersIn(BaseModel):
    user_ids: List[int] = Field(default_factory=list)


class AccessIn(BaseModel):
    user_id: Optional[int] = None
    group_id: Optional[int] = None
    level: str  # none | read | write


@router.put("/api/admin/tags/{tag_id}/managers")
def admin_set_managers(tag_id: int, body: ManagersIn, _: sqlite3.Row = Depends(admin_user),
                       conn: sqlite3.Connection = Depends(db.get_conn)):
    if conn.execute("SELECT 1 FROM tags WHERE id = ?", (tag_id,)).fetchone() is None:
        raise error(404, "tag_not_found")
    with db.transaction(conn):
        conn.execute("DELETE FROM tag_managers WHERE tag_id = ?", (tag_id,))
        for uid in dict.fromkeys(body.user_ids):
            if conn.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone() is None:
                raise error(404, "user_id_not_found", id=uid)
            conn.execute("INSERT INTO tag_managers (tag_id, user_id) VALUES (?, ?)", (tag_id, uid))
    return {"ok": True}


@router.get("/api/manage/tags")
def managed_tags(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """The tags the user manages, who has access to them, and the directory needed to give access:
    active accounts (identifier and name only) and groups."""
    tags = conn.execute("""SELECT t.id, t.name, (SELECT COUNT(*) FROM ref_tags rt WHERE rt.tag_id = t.id) AS refs
                             FROM tags t JOIN tag_managers m ON m.tag_id = t.id AND m.user_id = ?
                            ORDER BY t.name""", (user["id"],)).fetchall()
    result = []
    for t in tags:
        users = conn.execute("""SELECT u.id, u.username, u.full_name, g.level FROM grants g JOIN users u ON u.id = g.user_id
                                 WHERE g.tag_id = ? ORDER BY u.username COLLATE NOCASE""", (t["id"],)).fetchall()
        groups = conn.execute("""SELECT gr.id, gr.name, g.level FROM group_grants g JOIN groups gr ON gr.id = g.group_id
                                  WHERE g.tag_id = ? ORDER BY gr.name COLLATE NOCASE""", (t["id"],)).fetchall()
        managers = conn.execute("""SELECT u.id, u.username, u.full_name FROM tag_managers m JOIN users u ON u.id = m.user_id
                                    WHERE m.tag_id = ? ORDER BY u.username COLLATE NOCASE""", (t["id"],)).fetchall()
        result.append({
            "id": t["id"], "name": t["name"], "refs": t["refs"],
            "users": [dict(user_brief(u), level=u["level"]) for u in users],
            "groups": [{"id": g["id"], "name": g["name"], "level": g["level"]} for g in groups],
            "managers": [user_brief(m) for m in managers],
        })
    directory = {}
    if result:
        directory = {
            "users": [user_brief(u) for u in conn.execute(
                "SELECT id, username, full_name FROM users WHERE active = 1 AND role != 'admin' ORDER BY username COLLATE NOCASE")],
            "groups": [{"id": g["id"], "name": g["name"]} for g in conn.execute("SELECT id, name FROM groups ORDER BY name COLLATE NOCASE")],
        }
    return {"tags": result, "directory": directory}


@router.put("/api/manage/tags/{tag_id}/access")
def manager_set_access(tag_id: int, body: AccessIn, user: sqlite3.Row = Depends(current_user),
                       conn: sqlite3.Connection = Depends(db.get_conn)):
    """A tag manager (or an admin) gives / removes 'read' or 'write' on the tag to an account or a group."""
    if conn.execute("SELECT 1 FROM tags WHERE id = ?", (tag_id,)).fetchone() is None:
        raise error(404, "tag_not_found")
    if not access.manages_tag(conn, user, tag_id):
        raise error(403, "not_tag_manager")
    level = check_level(body.level)
    check_grantee(conn, body.user_id, body.group_id)
    if body.user_id is not None:
        target = conn.execute("SELECT active FROM users WHERE id = ?", (body.user_id,)).fetchone()
        if not target["active"] and level != "none":
            raise error(404, "user_not_found")
    with db.transaction(conn):
        set_grant(conn, body.user_id, tag_id, level, body.group_id)
    return {"ok": True}


# ======================================================================= news

NEWS_SQL = f"""
SELECT e.id, e.kind, e.detail, e.created_at, e.ref_id, r.citekey, r.title, u.username, u.full_name
  FROM events e JOIN refs r ON r.id = e.ref_id LEFT JOIN users u ON u.id = e.user_id
 WHERE (e.user_id IS NULL OR e.user_id != :uid) AND e.created_at {{op}} :since AND {{visible}}
 ORDER BY e.created_at DESC, e.id DESC
"""


@router.get("/api/news")
def news(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """What the others did on the references I can see: newest first, with the number not seen yet."""
    since = (datetime.now(timezone.utc) - timedelta(days=NEWS_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    if user["news_cleared_at"]:
        since = max(since, user["news_cleared_at"])
    seen = user["news_seen_at"] or "1970-01-01 00:00:00"
    visible = access.visible_refs_sql(user)
    rows = conn.execute(NEWS_SQL.format(op=">", visible=visible) + " LIMIT 60", {"uid": user["id"], "since": since}).fetchall()
    unseen = conn.execute(f"SELECT COUNT(*) AS n FROM ({NEWS_SQL.format(op='>', visible=visible)})",
                          {"uid": user["id"], "since": max(seen, since)}).fetchone()["n"]
    return {
        "unseen": unseen, "seen_at": seen,
        "items": [{
            "id": e["id"], "kind": e["kind"], "detail": e["detail"], "created_at": e["created_at"],
            "ref_id": e["ref_id"], "citekey": e["citekey"], "title": e["title"],
            "actor": e["username"], "actor_name": e["full_name"] or e["username"] or "",
            "unseen": e["created_at"] > seen,
        } for e in rows],
    }


@router.post("/api/news/seen")
def news_seen(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    conn.execute("UPDATE users SET news_seen_at = ? WHERE id = ?", (now_iso(), user["id"]))
    old = (datetime.now(timezone.utc) - timedelta(days=EVENTS_KEEP_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("DELETE FROM events WHERE created_at < ?", (old,))
    return {"ok": True}


@router.post("/api/news/clear")
def news_clear(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    """Delete my notifications (for me only): the ones until now are no longer shown."""
    now = now_iso()
    conn.execute("UPDATE users SET news_cleared_at = ?, news_seen_at = ? WHERE id = ?", (now, now, user["id"]))
    return {"ok": True}


# =============================================================== export links

class LinkIn(BaseModel):
    name: str = ""
    tags: List[str] = Field(default_factory=list)
    match: str = "any"
    days: Optional[int] = None  # validity in days, None = permanent


def link_json(row: sqlite3.Row) -> Dict:
    expired = row["expires_at"] is not None and row["expires_at"] <= now_iso()
    return {
        "id": row["id"], "name": row["name"], "tags": json.loads(row["tags"]), "match": row["match"],
        "expires_at": row["expires_at"], "expired": expired, "created_at": row["created_at"],
        "last_used_at": row["last_used_at"], "url": f"/export/{row['token']}.bib",
    }


@router.get("/api/export-links")
def my_links(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    return [link_json(r) for r in conn.execute(
        "SELECT * FROM export_links WHERE user_id = ? ORDER BY created_at DESC, id DESC", (user["id"],))]


@router.post("/api/export-links")
def create_link(body: LinkIn, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    if body.match not in ("any", "all"):
        raise error(400, "level_invalid")
    if body.days is not None and not 1 <= body.days <= 3650:
        raise error(400, "duration_invalid")
    expires = None
    if body.days is not None:
        expires = (datetime.now(timezone.utc) + timedelta(days=body.days)).strftime("%Y-%m-%d %H:%M:%S")
    name = re.sub(r"\s+", " ", body.name or "").strip()[:80]
    cur = conn.execute("INSERT INTO export_links (token, user_id, name, tags, match, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
                       (secrets.token_urlsafe(24), user["id"], name, json.dumps(normalize_tags(body.tags), ensure_ascii=False),
                        body.match, expires))
    return link_json(conn.execute("SELECT * FROM export_links WHERE id = ?", (cur.lastrowid,)).fetchone())


@router.delete("/api/export-links/{link_id}")
def delete_link(link_id: int, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(db.get_conn)):
    conn.execute("DELETE FROM export_links WHERE id = ? AND user_id = ?", (link_id, user["id"]))
    return {"ok": True}


@router.get("/export/{token}")
def export_by_link(token: str, conn: sqlite3.Connection = Depends(db.get_conn)):
    """Public .bib behind a secret link (no login: for Overleaf, JabRef, LaTeX builds…).
    It contains what the creator of the link can see today, filtered by the link's tags."""
    token = token[:-4] if token.lower().endswith(".bib") else token
    link = conn.execute("SELECT * FROM export_links WHERE token = ?", (token,)).fetchone()
    if link is None:
        raise error(404, "link_not_found")
    if link["expires_at"] is not None and link["expires_at"] <= now_iso():
        raise error(410, "link_expired")
    owner = conn.execute("SELECT * FROM users WHERE id = ? AND active = 1", (link["user_id"],)).fetchone()
    if owner is None:
        raise error(404, "link_not_found")
    wanted = set(json.loads(link["tags"]))
    refs = list_refs(owner, conn)
    ids = [r["id"] for r in refs if not wanted
           or (wanted.issubset(r["tags"]) if link["match"] == "all" else wanted.intersection(r["tags"]))]
    conn.execute("UPDATE export_links SET last_used_at = ? WHERE id = ?", (now_iso(), link["id"]))
    filename = re.sub(r"[^\w.-]+", "-", link["name"] or "viberef").strip("-") or "viberef"
    response = export_response(conn, owner, ids, True, f"{filename}.bib")
    response.headers["Cache-Control"] = "no-store"
    return response
