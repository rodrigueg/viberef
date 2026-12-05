"""Who may see / edit which reference.

A user can READ a reference if he is admin, if he created it, or if the reference carries a tag
for which an administrator gave him 'read' or 'write' access.
He can EDIT it (fields, tags, PDF) if he is admin, its creator, or has 'write' access through a tag.
Only admins and the creator can DELETE it.
"""
import sqlite3
from typing import Optional

NONE, READ, WRITE, OWNER = 0, 1, 2, 3
LEVEL_NAMES = {READ: "read", WRITE: "write", OWNER: "owner"}

# SQL expression: best level granted through tags for user :uid on reference r
GRANT_LEVEL_SQL = """
(SELECT MAX(CASE g.level WHEN 'write' THEN 2 ELSE 1 END)
   FROM ref_tags rt JOIN grants g ON g.tag_id = rt.tag_id AND g.user_id = :uid
  WHERE rt.ref_id = r.id)
"""


def is_admin(user: sqlite3.Row) -> bool:
    return user is not None and user["role"] == "admin"


def level(conn: sqlite3.Connection, user: sqlite3.Row, ref_id: int) -> int:
    """Access level of user on a reference (NONE if it does not exist or is hidden)."""
    row = conn.execute(f"SELECT r.owner_id, {GRANT_LEVEL_SQL} AS g FROM refs r WHERE r.id = :rid",
                       {"uid": user["id"], "rid": ref_id}).fetchone()
    if row is None:
        return NONE
    if is_admin(user) or row["owner_id"] == user["id"]:
        return OWNER
    return row["g"] or NONE


def visible_refs_sql(user: sqlite3.Row) -> str:
    """WHERE clause selecting the references visible to the user (alias r, parameter :uid)."""
    if is_admin(user):
        return "1 = 1"
    return f"(r.owner_id = :uid OR {GRANT_LEVEL_SQL} IS NOT NULL)"


def level_sql(user: sqlite3.Row) -> str:
    """SQL expression giving the access level (alias r, parameter :uid)."""
    if is_admin(user):
        return str(OWNER)
    return f"(CASE WHEN r.owner_id = :uid THEN {OWNER} ELSE COALESCE({GRANT_LEVEL_SQL}, 0) END)"


def name(lvl: int) -> Optional[str]:
    return LEVEL_NAMES.get(lvl)
