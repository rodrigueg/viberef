"""Who may see / edit which reference.

A user can READ a reference if he is admin, if he created it, or if the reference carries a tag
that gives him 'read' or 'write' access: directly, through one of his groups, or because he manages the tag.
He can EDIT it (fields, tags, PDF) if he is admin, its creator, or has 'write' access through a tag
(a tag manager has 'write' on the references of his tag).
Only admins and the creator can DELETE it.
"""
import sqlite3
from typing import Optional

NONE, READ, WRITE, OWNER = 0, 1, 2, 3
LEVEL_NAMES = {READ: "read", WRITE: "write", OWNER: "owner"}

# SQL expression: best level (1 read, 2 write, NULL none) given by the tags of reference r to user :uid,
# through a personal grant, a grant to one of his groups, or because he manages the tag
GRANT_LEVEL_SQL = """
NULLIF(MAX(
  COALESCE((SELECT MAX(CASE g.level WHEN 'write' THEN 2 ELSE 1 END)
              FROM ref_tags rt JOIN grants g ON g.tag_id = rt.tag_id AND g.user_id = :uid
             WHERE rt.ref_id = r.id), 0),
  COALESCE((SELECT MAX(CASE gg.level WHEN 'write' THEN 2 ELSE 1 END)
              FROM ref_tags rt JOIN group_grants gg ON gg.tag_id = rt.tag_id
                               JOIN group_members gm ON gm.group_id = gg.group_id AND gm.user_id = :uid
             WHERE rt.ref_id = r.id), 0),
  COALESCE((SELECT 2 FROM ref_tags rt JOIN tag_managers tm ON tm.tag_id = rt.tag_id AND tm.user_id = :uid
             WHERE rt.ref_id = r.id LIMIT 1), 0)
), 0)
"""

# tags that give the user :uid some access (personal grant, group grant, or managed), with their best level
USER_TAGS_SQL = """
SELECT tag_id, MAX(lvl) AS lvl FROM (
  SELECT tag_id, CASE level WHEN 'write' THEN 2 ELSE 1 END AS lvl FROM grants WHERE user_id = :uid
  UNION ALL
  SELECT gg.tag_id, CASE gg.level WHEN 'write' THEN 2 ELSE 1 END
    FROM group_grants gg JOIN group_members gm ON gm.group_id = gg.group_id WHERE gm.user_id = :uid
  UNION ALL
  SELECT tag_id, 2 FROM tag_managers WHERE user_id = :uid
) GROUP BY tag_id
"""


def manages_tag(conn: sqlite3.Connection, user: sqlite3.Row, tag_id: int) -> bool:
    if is_admin(user):
        return True
    return conn.execute("SELECT 1 FROM tag_managers WHERE tag_id = ? AND user_id = ?",
                        (tag_id, user["id"])).fetchone() is not None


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
