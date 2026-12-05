"""Passwords (scrypt, standard library) and session tokens."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from threading import Lock

_N, _R, _P = 2 ** 14, 8, 1  # ~16 MB of memory per hash, fine on a Raspberry Pi


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt_hex, digest_hex = stored.split("$")
        if algo != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex),
                                n=int(n), r=int(r), p=int(p), dklen=len(digest_hex) // 2)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


# a hash to compare against when the user does not exist (same timing as a real check)
DUMMY_HASH = hash_password(secrets.token_hex(8))


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii", "ignore")).hexdigest()


class LoginThrottle:
    """At most `limit` failed logins per (ip, username) in `window` seconds."""

    def __init__(self, limit: int = 8, window: int = 900) -> None:
        self.limit = limit
        self.window = window
        self._failures = defaultdict(list)
        self._lock = Lock()

    def _recent(self, key) -> list:
        now = time.monotonic()
        items = [t for t in self._failures.get(key, []) if now - t < self.window]
        self._failures[key] = items
        return items

    def blocked(self, key) -> bool:
        with self._lock:
            return len(self._recent(key)) >= self.limit

    def failed(self, key) -> None:
        with self._lock:
            self._recent(key).append(time.monotonic())

    def reset(self, key) -> None:
        with self._lock:
            self._failures.pop(key, None)


throttle = LoginThrottle()
