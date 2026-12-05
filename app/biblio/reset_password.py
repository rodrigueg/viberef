"""Reset the password of an account from the command line (lost admin password).

    docker compose exec viberef python -m biblio.reset_password            # account "admin"
    docker compose exec viberef python -m biblio.reset_password alice      # another account
    docker compose exec viberef python -m biblio.reset_password alice 'new-password'

Prints the new password (random if none is given), re-enables the account and logs out its sessions.
"""
import secrets
import sys

from . import db, security
from .config import settings


def main(argv) -> int:
    username = argv[1] if len(argv) > 1 else settings.admin_user
    password = argv[2] if len(argv) > 2 else secrets.token_urlsafe(12)
    if len(password) < 8:
        print("The password must have at least 8 characters.", file=sys.stderr)
        return 2
    db.init()
    conn = db.connect()
    try:
        user = conn.execute("SELECT id, role FROM users WHERE username = ?", (username,)).fetchone()
        if user is None:
            names = ", ".join(r["username"] for r in conn.execute("SELECT username FROM users ORDER BY username"))
            print(f"No account named '{username}'. Accounts: {names or '(none)'}", file=sys.stderr)
            return 1
        with db.transaction(conn):
            conn.execute("UPDATE users SET password_hash = ?, active = 1 WHERE id = ?",
                         (security.hash_password(password), user["id"]))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    finally:
        conn.close()
    print(f"New password for {username} ({user['role']}): {password}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
