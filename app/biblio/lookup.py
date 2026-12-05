"""Online lookup of a reference from an identifier: DOI, arXiv, PubMed (PMID) or ISBN.

Each lookup returns one BibTeX entry {"type", "key", "fields"}; the key is chosen later (JabRef style).
Sources: doi.org (content negotiation), the arXiv API, NCBI E-utilities, Open Library then Google Books.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

from . import bibtex
from .bibtex import BibTeXError

USER_AGENT = "VibeRef/1.0 (self-hosted reference manager)"
TIMEOUT = 20

ARXIV_NEW = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")
ARXIV_OLD = re.compile(r"^([a-z-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?$")

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


class LookupError_(Exception):
    """Error with a translatable message key and the HTTP status to answer."""

    def __init__(self, status: int, message_key: str, /, **kwargs) -> None:
        super().__init__(message_key)
        self.status, self.message_key, self.kwargs = status, message_key, kwargs


# ---------------------------------------------------------------- detection

def _isbn_ok(digits: str) -> bool:
    if len(digits) == 10:
        total = sum((10 - i) * (10 if c in "Xx" else int(c)) for i, c in enumerate(digits))
        return total % 11 == 0
    if len(digits) == 13 and digits.isdigit():
        total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(digits))
        return total % 10 == 0
    return False


def detect(text: str) -> Tuple[str, str]:
    """('doi' | 'arxiv' | 'pmid' | 'isbn', normalized value). Accepts plain identifiers, prefixes and URLs."""
    s = (text or "").strip()
    if not s:
        raise LookupError_(400, "id_invalid")

    # DOI: 10.xxxx/…, doi:…, https://doi.org/…  (arXiv DOIs 10.48550/arXiv.… go to arXiv)
    m = re.match(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?(10\.\d{4,9}/\S+)$", s, re.IGNORECASE)
    if m:
        doi = urllib.parse.unquote(m.group(1))
        a = re.match(r"^10\.48550/arxiv\.(.+)$", doi, re.IGNORECASE)
        if a and (ARXIV_NEW.match(a.group(1)) or ARXIV_OLD.match(a.group(1))):
            return "arxiv", (ARXIV_NEW.match(a.group(1)) or ARXIV_OLD.match(a.group(1))).group(1)
        return "doi", doi

    # arXiv: 2301.01234, 2301.01234v2, arXiv:…, https://arxiv.org/abs/… or /pdf/….pdf, hep-th/9901001
    a = re.sub(r"^(?:https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf)/|arxiv:\s*)", "", s, flags=re.IGNORECASE)
    a = re.sub(r"\.pdf$", "", a, flags=re.IGNORECASE)
    m = ARXIV_NEW.match(a) or ARXIV_OLD.match(a)
    if m:
        return "arxiv", m.group(1)  # without the version: the key and duplicates do not depend on it

    # PubMed: PMID:123, pmid 123, https://pubmed.ncbi.nlm.nih.gov/123/
    m = re.match(r"^(?:https?://(?:www\.)?(?:pubmed\.ncbi\.nlm\.nih\.gov|ncbi\.nlm\.nih\.gov/pubmed)/|pmid\s*:?\s*)(\d{1,9})/?$",
                 s, re.IGNORECASE)
    if m:
        return "pmid", m.group(1)

    # ISBN: 10 or 13 characters once hyphens / spaces are removed, with a valid check digit
    digits = re.sub(r"^isbn(?:-1[03])?\s*:?\s*", "", s, flags=re.IGNORECASE)
    digits = re.sub(r"[\s-]", "", digits)
    if re.fullmatch(r"\d{9}[\dXx]|\d{13}", digits) and _isbn_ok(digits):
        return "isbn", digits.upper()

    # bare number: a PMID (up to 9 digits) – ISBNs are 10 / 13 digits with a check digit
    if re.fullmatch(r"\d{1,9}", s):
        return "pmid", s
    raise LookupError_(400, "id_invalid")


# ------------------------------------------------------------------- helpers

def _get(url: str, accept: str, source: str, not_found_key: str) -> bytes:
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read(3_000_000)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise LookupError_(404, not_found_key)
        raise LookupError_(502, "lookup_http", source=source, code=exc.code)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LookupError_(502, "lookup_unreachable", source=source, err=exc)


def _json(data: bytes, source: str):
    try:
        return json.loads(data.decode("utf-8", errors="replace"))
    except ValueError as exc:
        raise LookupError_(502, "lookup_unreadable", source=source, err=exc)


def tex(value) -> str:
    """Plain text -> BibTeX field value: escape the LaTeX special characters, collapse white space."""
    s = re.sub(r"\s+", " ", str(value or "")).strip()
    s = s.replace("\\", "").replace("{", "").replace("}", "")
    return re.sub(r"([&%#_$])", r"\\\1", s)


def _entry(entry_type: str, fields: Dict[str, str]) -> Dict:
    return {"type": entry_type, "key": "", "fields": {k: v for k, v in fields.items() if v}}


def _authors(names: List[str]) -> str:
    return " and ".join(tex(n) for n in names if n and n.strip())


# ----------------------------------------------------------------------- DOI

def from_doi(doi: str) -> Dict:
    data = _get("https://doi.org/" + urllib.parse.quote(doi, safe="/:;()._-<>[]"),
                "application/x-bibtex; charset=utf-8", "doi.org", "doi_not_found")
    try:
        entries = bibtex.parse(data.decode("utf-8", errors="replace"))
    except BibTeXError as exc:
        raise LookupError_(502, "lookup_unreadable", source="doi.org", err=exc)
    if not entries:
        raise LookupError_(502, "doi_no_bibtex")
    entry = entries[0]
    entry["fields"].setdefault("doi", doi)
    return entry


# --------------------------------------------------------------------- arXiv

ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV = "{http://arxiv.org/schemas/atom}"


def from_arxiv(arxiv_id: str) -> Dict:
    data = _get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": arxiv_id, "max_results": 1}),
                "application/atom+xml", "arXiv", "arxiv_not_found")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise LookupError_(502, "lookup_unreadable", source="arXiv", err=exc)
    entry = root.find(f"{ATOM}entry")
    if entry is None or "/api/errors" in (entry.findtext(f"{ATOM}id") or "") or not entry.findtext(f"{ATOM}title"):
        raise LookupError_(404, "arxiv_not_found")
    published = entry.findtext(f"{ATOM}published") or ""
    primary = entry.find(f"{ARXIV}primary_category")
    journal_ref = entry.findtext(f"{ARXIV}journal_ref") or ""
    fields = {
        "author": _authors([a.findtext(f"{ATOM}name") or "" for a in entry.findall(f"{ATOM}author")]),
        "title": tex(entry.findtext(f"{ATOM}title")),
        "year": published[:4],
        "month": published[5:7].lstrip("0"),
        "eprint": arxiv_id,
        "archiveprefix": "arXiv",
        "primaryclass": primary.get("term", "") if primary is not None else "",
        "doi": (entry.findtext(f"{ARXIV}doi") or "").strip(),
        "journal": tex(journal_ref),
        "url": f"https://arxiv.org/abs/{arxiv_id}",
        "abstract": tex(entry.findtext(f"{ATOM}summary")),
    }
    # published version (journal_ref / DOI) -> article, otherwise a preprint (misc, like JabRef)
    return _entry("article" if journal_ref else "misc", fields)


# -------------------------------------------------------------------- PubMed

def _pubmed_name(name: str) -> str:
    """'Dupont JM' -> 'Dupont, J. M.'"""
    parts = (name or "").strip().rsplit(" ", 1)
    if len(parts) == 2 and re.fullmatch(r"[A-Z]{1,4}", parts[1]):
        return f"{parts[0]}, {' '.join(c + '.' for c in parts[1])}"
    return name


def from_pubmed(pmid: str) -> Dict:
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode(
        {"db": "pubmed", "id": pmid, "retmode": "json", "tool": "viberef"})
    data = _json(_get(url, "application/json", "PubMed", "pmid_not_found"), "PubMed")
    doc = (data.get("result") or {}).get(pmid)
    if not doc or doc.get("error") or not doc.get("title"):
        raise LookupError_(404, "pmid_not_found")
    ids = {a.get("idtype"): a.get("value") for a in doc.get("articleids", []) if isinstance(a, dict)}
    doi = (ids.get("doi") or "").strip()
    # with a DOI, doi.org gives richer metadata (full first names); keep the PMID with it
    if doi:
        try:
            entry = from_doi(doi)
            entry["fields"]["pmid"] = pmid
            if ids.get("pmc"):
                entry["fields"].setdefault("pmcid", ids["pmc"])
            return entry
        except LookupError_:
            pass
    pubdate = doc.get("pubdate") or doc.get("epubdate") or ""
    year = re.search(r"\d{4}", pubdate)
    month = re.search(r"\b([A-Z][a-z]{2})\b", pubdate)
    fields = {
        "author": _authors([_pubmed_name(a.get("name", "")) for a in doc.get("authors", [])
                            if isinstance(a, dict) and a.get("authtype", "Author") == "Author"]),
        "title": tex((doc.get("title") or "").rstrip(".")),
        "journal": tex(doc.get("fulljournalname") or doc.get("source")),
        "year": year.group(0) if year else "",
        "month": str(MONTHS.get(month.group(1).lower(), "")) if month else "",
        "volume": tex(doc.get("volume")),
        "number": tex(doc.get("issue")),
        "pages": tex(doc.get("pages")).replace("-", "--") if doc.get("pages") else "",
        "doi": doi,
        "pmid": pmid,
        "pmcid": ids.get("pmc", ""),
        "issn": doc.get("issn") or doc.get("essn") or "",
    }
    return _entry("article", fields)


# ---------------------------------------------------------------------- ISBN

def _isbn_from_openlibrary(isbn: str) -> Optional[Dict]:
    url = "https://openlibrary.org/api/books?" + urllib.parse.urlencode({"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"})
    data = _json(_get(url, "application/json", "Open Library", "isbn_not_found"), "Open Library")
    book = data.get(f"ISBN:{isbn}") if isinstance(data, dict) else None
    if not book or not book.get("title"):
        return None
    title = book["title"] + (": " + book["subtitle"] if book.get("subtitle") else "")
    year = re.search(r"\d{4}", book.get("publish_date") or "")
    places = [p.get("name", "") for p in book.get("publish_places", []) if isinstance(p, dict)]
    return _entry("book", {
        "author": _authors([a.get("name", "") for a in book.get("authors", []) if isinstance(a, dict)]),
        "title": tex(title),
        "publisher": tex(", ".join(p.get("name", "") for p in book.get("publishers", []) if isinstance(p, dict))),
        "address": tex(places[0]) if places else "",
        "year": year.group(0) if year else "",
        "pagetotal": str(book.get("number_of_pages") or ""),
        "isbn": isbn,
    })


def _isbn_from_google(isbn: str) -> Optional[Dict]:
    url = "https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode({"q": f"isbn:{isbn}"})
    data = _json(_get(url, "application/json", "Google Books", "isbn_not_found"), "Google Books")
    items = data.get("items") or []
    if not items:
        return None
    info = items[0].get("volumeInfo") or {}
    if not info.get("title"):
        return None
    title = info["title"] + (": " + info["subtitle"] if info.get("subtitle") else "")
    year = re.search(r"\d{4}", info.get("publishedDate") or "")
    return _entry("book", {
        "author": _authors(info.get("authors") or []),
        "title": tex(title),
        "publisher": tex(info.get("publisher")),
        "year": year.group(0) if year else "",
        "pagetotal": str(info.get("pageCount") or ""),
        "isbn": isbn,
    })


def from_isbn(isbn: str) -> Dict:
    errors = []
    for source in (_isbn_from_openlibrary, _isbn_from_google):
        try:
            entry = source(isbn)
            if entry:
                return entry
        except LookupError_ as exc:
            errors.append(exc)
    unreachable = [e for e in errors if e.status == 502]
    if len(unreachable) == 2:
        raise unreachable[0]
    raise LookupError_(404, "isbn_not_found")


def fetch(kind: str, value: str) -> Dict:
    return {"doi": from_doi, "arxiv": from_arxiv, "pmid": from_pubmed, "isbn": from_isbn}[kind](value)
