"""BibTeX parsing / writing and helpers for display."""
import re
import unicodedata
from typing import Dict, List, Tuple

import bibtexparser
from bibtexparser.bparser import BibTexParser

from .i18n import t

KEY_RE = re.compile(r"^[^\s,{}()\"#%'=\\~]{1,120}$")
TYPE_RE = re.compile(r"^[A-Za-z]{1,40}$")

# fields written first, in this order; the others follow alphabetically
FIELD_ORDER = ["author", "editor", "title", "booktitle", "journal", "year", "month", "volume", "number",
               "pages", "publisher", "address", "doi", "url", "isbn", "issn", "keywords", "abstract"]


class BibTeXError(ValueError):
    """Error with a translatable message (see i18n.py)."""

    def __init__(self, message_key: str, /, **kwargs) -> None:
        super().__init__(message_key)
        self.message_key = message_key
        self.kwargs = kwargs

    def __str__(self) -> str:
        return t(self.message_key, **self.kwargs)


def _parser() -> BibTexParser:
    parser = BibTexParser(common_strings=True, ignore_nonstandard_types=False, interpolate_strings=True)
    parser.homogenize_fields = False
    return parser


def parse(text: str) -> List[Dict]:
    """Parse BibTeX text. Returns a list of {"type", "key", "fields"} (field names in lower case)."""
    if not text or not text.strip():
        return []
    try:
        database = bibtexparser.loads(text, parser=_parser())
    except Exception as exc:  # bibtexparser raises various exceptions on broken input
        raise BibTeXError("bib_unreadable", err=exc) from exc
    entries = []
    for e in database.entries:
        fields = {k.lower(): v for k, v in e.items() if k not in ("ENTRYTYPE", "ID")}
        entries.append({"type": e.get("ENTRYTYPE", "misc").lower(), "key": e.get("ID", "").strip(), "fields": fields})
    return entries


def _sorted_fields(fields: Dict[str, str]) -> List[Tuple[str, str]]:
    known = [(f, fields[f]) for f in FIELD_ORDER if f in fields]
    rest = sorted((k, v) for k, v in fields.items() if k not in FIELD_ORDER)
    return known + rest


def _balanced(value: str) -> bool:
    depth = 0
    for i, ch in enumerate(value):
        if ch == "{" and (i == 0 or value[i - 1] != "\\"):
            depth += 1
        elif ch == "}" and (i == 0 or value[i - 1] != "\\"):
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def format_entry(entry_type: str, key: str, fields: Dict[str, str]) -> str:
    lines = [f"@{entry_type}{{{key},"]
    items = [(k, v) for k, v in _sorted_fields(fields) if v is not None and str(v).strip() != ""]
    width = max((len(k) for k, _ in items), default=0)
    for k, v in items:
        value = str(v).replace("\r\n", "\n").strip()
        if not _balanced(value):
            # keep the file readable by BibTeX: escape unbalanced braces
            value = value.replace("{", r"\{").replace("}", r"\}")
        lines.append(f"  {k.ljust(width)} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def validate_entry(entry: Dict) -> None:
    if not entry.get("key") or not KEY_RE.match(entry["key"]):
        raise BibTeXError("key_invalid", key=entry.get("key", ""))
    if not TYPE_RE.match(entry.get("type", "")):
        raise BibTeXError("type_invalid", type=entry.get("type", ""))


# ---------------------------------------------------------------- plain text

_ACCENTS = {"'": "\u0301", "`": "\u0300", "^": "\u0302", '"': "\u0308", "~": "\u0303", "=": "\u0304",
            ".": "\u0307", "u": "\u0306", "v": "\u030c", "H": "\u030b", "c": "\u0327", "k": "\u0328"}
_SYMBOLS = {r"\ss": "ß", r"\o": "ø", r"\O": "Ø", r"\ae": "æ", r"\AE": "Æ", r"\oe": "œ", r"\OE": "Œ",
            r"\aa": "å", r"\AA": "Å", r"\l": "ł", r"\L": "Ł", r"\i": "ı", r"\&": "&", r"\%": "%",
            r"\_": "_", r"\$": "$", r"\#": "#", "--": "–", "~": " "}


def latex_to_text(value: str) -> str:
    """Rough LaTeX -> Unicode conversion, for display and search only."""
    if not value:
        return ""
    s = value

    def accent(m):
        cmd, letter = m.group(1), m.group(2)
        if letter == r"\i":
            letter = "i"
        return unicodedata.normalize("NFC", letter + _ACCENTS.get(cmd, ""))

    # {\'e}, \'{e}, \'e, \c{c}, \c c
    s = re.sub(r"\\([\'`^\"~=.uvHck])\s*\{?(\\i|[A-Za-z])\}?", accent, s)
    for k, v in _SYMBOLS.items():
        s = s.replace(k + "{}", v).replace("{" + k + "}", v)
    for k in sorted(_SYMBOLS, key=len, reverse=True):
        if k.startswith("\\") and k[1:].isalpha():
            s = re.sub(re.escape(k) + r"(?![A-Za-z])\s?", _SYMBOLS[k], s)
        else:
            s = s.replace(k, _SYMBOLS[k])
    # \emph{x}, \textit{x} ... -> x
    s = re.sub(r"\\[A-Za-z]+\*?\s*\{([^{}]*)\}", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


_ASCII = {"ß": "ss", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe", "ø": "o", "Ø": "O", "ł": "l", "Ł": "L",
          "đ": "d", "Đ": "D", "ð": "d", "þ": "th", "Þ": "Th", "ı": "i"}


def _split_top(value: str, sep: str) -> List[str]:
    """Split on a separator outside braces ("{Smith and Sons} and Doe" -> 2 names)."""
    parts, depth, cur, i = [], 0, "", 0
    low = value.lower()
    while i < len(value):
        c = value[i]
        depth += (c == "{") - (c == "}")
        if depth == 0 and low.startswith(sep, i):
            parts.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += c
        i += 1
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _last_name(name: str) -> str:
    """BibTeX name -> last name with its 'von' part: "van der Berg, Jan" / "Jan van der Berg" -> "van der Berg"."""
    parts = _split_top(name, ",")
    if len(parts) > 1:
        return parts[0]
    words = _split_top(name, " ")
    if len(words) <= 1:
        return name
    # the last name starts at the first lowercase word (von part), else it is the last word
    for i, w in enumerate(words[:-1]):
        if w[:1].islower():
            return " ".join(words[i:])
    return words[-1]


def generate_key(fields: Dict[str, str]) -> str:
    """JabRef default key pattern [auth][year]: last name of the first author + year, e.g. Dupont2020.
    Accents are removed and only letters and digits are kept. Empty when there is neither author nor year."""
    raw = fields.get("author") or fields.get("editor") or ""
    names = _split_top(raw, " and ")
    last = latex_to_text(_last_name(names[0])) if names else ""
    last = "".join(_ASCII.get(c, c) for c in last)
    last = unicodedata.normalize("NFKD", last).encode("ascii", "ignore").decode()
    last = re.sub(r"[^A-Za-z0-9]", "", last)
    m = re.search(r"\d{4}", fields.get("year") or fields.get("date") or "")
    return last + (m.group(0) if m else "")


def authors_short(fields: Dict[str, str]) -> str:
    raw = fields.get("author") or fields.get("editor") or ""
    names = [n.strip() for n in re.split(r"\s+and\s+", raw, flags=re.IGNORECASE) if n.strip()]
    clean = []
    for n in names:
        n = latex_to_text(n)
        if "," in n:
            last, first = [p.strip() for p in n.split(",", 1)]
            n = f"{first} {last}".strip()
        clean.append(n)
    return "; ".join(clean)


def summary(fields: Dict[str, str]) -> Dict[str, str]:
    """Plain text columns stored next to the raw fields."""
    venue = fields.get("journal") or fields.get("booktitle") or fields.get("publisher") or fields.get("school") \
        or fields.get("institution") or fields.get("howpublished") or ""
    year = latex_to_text(fields.get("year", ""))
    if not year and fields.get("date"):
        year = fields["date"][:4]
    doi = fields.get("doi", "").strip()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi, flags=re.IGNORECASE)
    return {
        "title": latex_to_text(fields.get("title", "")),
        "authors": authors_short(fields),
        "year": year,
        "venue": latex_to_text(venue),
        "doi": doi,
    }


def normalize_doi(doi: str) -> str:
    doi = (doi or "").strip()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi, flags=re.IGNORECASE)
    if not re.match(r"^10\.\d{4,9}/\S+$", doi):
        raise BibTeXError("doi_invalid")
    return doi
