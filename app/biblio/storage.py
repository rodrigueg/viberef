"""Files on disk, in the references folder (a plain folder on the host, see docker-compose.yml):

    references/
      library.bib        every reference, regenerated after each change (read-only copy, JabRef compatible:
                         tags in `groups`, PDF in `file`)
      pdf/<citekey>.pdf  the PDF files, named after the BibTeX key

The SQLite database (data folder) stays the source of truth; library.bib is a mirror of it.
"""
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from . import bibtex, db
from .config import settings

log = logging.getLogger("viberef")

LIBRARY_NAME = "library.bib"


def pdf_dir() -> Path:
    return settings.references_dir / "pdf"


def library_path() -> Path:
    return settings.references_dir / LIBRARY_NAME


def init() -> None:
    pdf_dir().mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------------- PDF files

def safe_filename(citekey: str) -> str:
    """BibTeX key -> file name without path separators or odd characters."""
    name = re.sub(r"[^\w.+-]", "_", citekey, flags=re.UNICODE).strip("._") or "ref"
    return name[:120]


def pdf_path(row: sqlite3.Row) -> Optional[Path]:
    """Path of the PDF of a reference row (needs the pdf_file column), None if there is none."""
    if row["pdf_size"] is None or not row["pdf_file"]:
        return None
    return pdf_dir() / row["pdf_file"]


def choose_pdf_file(conn: sqlite3.Connection, ref_id: int, citekey: str) -> str:
    """<key>.pdf, or <key>-<id>.pdf if another reference already uses that name."""
    base = safe_filename(citekey)
    for name in (f"{base}.pdf", f"{base}-{ref_id}.pdf"):
        other = conn.execute("SELECT id FROM refs WHERE pdf_file = ? AND id != ?", (name, ref_id)).fetchone()
        if other is None:
            return name
    return f"{base}-{ref_id}-{os.getpid()}.pdf"


def rename_pdf(conn: sqlite3.Connection, ref_id: int, new_citekey: str) -> None:
    """Keep the PDF file name in line with the BibTeX key after the key changed."""
    row = conn.execute("SELECT pdf_file, pdf_size FROM refs WHERE id = ?", (ref_id,)).fetchone()
    if row is None or not row["pdf_file"] or row["pdf_size"] is None:
        return
    new_name = choose_pdf_file(conn, ref_id, new_citekey)
    if new_name == row["pdf_file"]:
        return
    old_path, new_path = pdf_dir() / row["pdf_file"], pdf_dir() / new_name
    try:
        if old_path.is_file():
            os.replace(old_path, new_path)
        conn.execute("UPDATE refs SET pdf_file = ? WHERE id = ?", (new_name, ref_id))
    except OSError as exc:
        log.warning("Could not rename %s -> %s: %s", old_path, new_path, exc)


def remove_pdf_file(name: Optional[str]) -> None:
    if not name:
        return
    try:
        (pdf_dir() / name).unlink()
    except FileNotFoundError:
        pass


def migrate_old_pdfs(conn: sqlite3.Connection) -> None:
    """Earlier versions stored PDFs as <data>/pdf/<id>.pdf: move them to <references>/pdf/<key>.pdf."""
    rows = conn.execute("SELECT id, citekey FROM refs WHERE pdf_size IS NOT NULL AND pdf_file IS NULL").fetchall()
    moved = 0
    for r in rows:
        candidates = [settings.data_dir / "pdf" / f"{r['id']}.pdf", pdf_dir() / f"{r['id']}.pdf"]
        source = next((p for p in candidates if p.is_file()), None)
        if source is None:
            conn.execute("UPDATE refs SET pdf_size = NULL, pdf_name = NULL WHERE id = ?", (r["id"],))
            log.warning("PDF of %s not found, reference marked without PDF", r["citekey"])
            continue
        name = choose_pdf_file(conn, r["id"], r["citekey"])
        shutil.move(str(source), str(pdf_dir() / name))  # works across file systems too
        try:
            os.chmod(pdf_dir() / name, 0o644)
        except OSError:
            pass
        conn.execute("UPDATE refs SET pdf_file = ? WHERE id = ?", (name, r["id"]))
        moved += 1
    if moved:
        log.info("Moved %d PDF file(s) to %s", moved, pdf_dir())
    old_dir = settings.data_dir / "pdf"
    try:
        if old_dir.is_dir() and old_dir != pdf_dir() and not any(old_dir.iterdir()):
            old_dir.rmdir()
    except OSError:
        pass


# ---------------------------------------------------------------- library.bib

def with_groups(fields: Dict, tags: List[str]) -> Dict:
    """Fields as exported: the tags are written in the `groups` field, like JabRef."""
    out = {k: v for k, v in fields.items() if k != "groups"}
    if tags:
        out["groups"] = ", ".join(tags)
    return out


def write_library(conn: sqlite3.Connection) -> int:
    """Rewrite references/library.bib from the database (atomic replace). Returns the number of entries."""
    rows = conn.execute("SELECT id, citekey, entry_type, fields, pdf_file, pdf_size FROM refs ORDER BY citekey COLLATE NOCASE").fetchall()
    tags: Dict[int, List[str]] = {}
    for t in conn.execute("SELECT rt.ref_id, t.name FROM ref_tags rt JOIN tags t ON t.id = rt.tag_id ORDER BY t.name"):
        tags.setdefault(t["ref_id"], []).append(t["name"])
    parts = [f"% VibeRef library — generated on {datetime.now():%Y-%m-%d %H:%M}, {len(rows)} reference(s).\n"
             "% Read-only copy: changes made here are overwritten. Edit the references in VibeRef.\n"
             "% Encoding: UTF-8"]
    for r in rows:
        fields = with_groups(json.loads(r["fields"]), tags.get(r["id"], []))
        if r["pdf_file"] and r["pdf_size"] is not None:
            fields["file"] = f":pdf/{r['pdf_file']}:PDF"  # JabRef link, relative to library.bib
        parts.append(bibtex.format_entry(r["entry_type"], r["citekey"], fields))
    content = "\n\n".join(parts) + "\n"
    target = library_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".library-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(content)
        os.chmod(tmp, 0o644)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return len(rows)


_timer: Optional[threading.Timer] = None
_timer_lock = threading.Lock()
_write_lock = threading.Lock()


def flush_library() -> None:
    """Write library.bib now (cancels a pending delayed write)."""
    global _timer
    with _timer_lock:
        if _timer is not None:
            _timer.cancel()
            _timer = None
    with _write_lock:
        conn = db.connect()
        try:
            write_library(conn)
        except Exception as exc:  # never break the app because of the mirror
            log.error("Could not write %s: %s", library_path(), exc)
        finally:
            conn.close()


def schedule_library_write(delay: float = 1.0) -> None:
    """Write library.bib a moment after the last change (several quick changes = one write)."""
    global _timer
    with _timer_lock:
        if _timer is not None:
            _timer.cancel()
        _timer = threading.Timer(delay, flush_library)
        _timer.daemon = True
        _timer.start()
