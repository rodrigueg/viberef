"""Configuration from environment variables (VIBEREF_*, old BIBLIO_* names still accepted)."""
import os
from pathlib import Path
from typing import Optional


def _env(name: str) -> Optional[str]:
    for prefix in ("VIBEREF_", "BIBLIO_"):
        value = os.environ.get(prefix + name)
        if value is not None and value.strip() != "":
            return value.strip()
    return None


def _bool(name: str, default: bool) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.lower() in ("1", "true", "yes", "on", "oui")


def _int(name: str, default: int) -> int:
    try:
        return int(_env(name) or default)
    except ValueError:
        return default


class Settings:
    def __init__(self) -> None:
        # database (accounts, tags, access rights, read marks)
        self.data_dir = Path(_env("DATA_DIR") or "/data")
        # references as plain files: library.bib + pdf/
        self.references_dir = Path(_env("REFERENCES_DIR") or "/references")
        self.admin_user = _env("ADMIN_USER") or "admin"
        self.admin_password = _env("ADMIN_PASSWORD") or ""
        self.allow_registration = _bool("ALLOW_REGISTRATION", False)
        self.max_pdf_mb = _int("MAX_PDF_MB", 250)
        self.session_days = _int("SESSION_DAYS", 30)
        # set to true when served over https (behind a reverse proxy)
        self.secure_cookies = _bool("SECURE_COOKIES", False)
        self.doi_lookup = _bool("DOI_LOOKUP", True)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "viberef.sqlite"


settings = Settings()
