"""Server messages in several languages.

The language of a request comes from the X-Lang header sent by the web page (the user's choice),
otherwise from Accept-Language. To add a language, add a dictionary to MESSAGES (missing keys fall back to English).
"""
from contextvars import ContextVar
from typing import Optional

DEFAULT_LANG = "en"

MESSAGES = {
    "en": {
        "csrf_missing": "Missing X-Requested-With: viberef header",
        "not_logged_in": "Not logged in",
        "session_expired": "Session expired",
        "admin_only": "Administrators only",
        "tag_invalid": "Invalid tag: “{name}” (1 to 50 characters, no comma)",
        "ref_not_found": "Reference not found",
        "ref_forbidden": "Insufficient rights on this reference",
        "duplicate_doi": "same DOI as {key}",
        "too_many_attempts": "Too many attempts, try again in a few minutes",
        "bad_credentials": "Wrong username or password",
        "registration_closed": "Registration is closed: ask an administrator for an account",
        "username_taken": "This username already exists",
        "username_invalid": "Username: 2 to 32 characters (letters, digits, . _ -)",
        "password_too_short": "Password: at least {n} characters",
        "current_password_wrong": "Current password is wrong",
        "bib_too_big": "The .bib file is too big (20 MB max)",
        "no_entries": "No BibTeX entry found",
        "doi_disabled": "Online lookup (DOI, arXiv, PubMed, ISBN) is disabled",
        "id_invalid": "Unrecognised identifier: expected a DOI, an arXiv id, a PubMed ID (PMID) or an ISBN",
        "arxiv_not_found": "arXiv identifier not found",
        "pmid_not_found": "PubMed ID not found",
        "isbn_not_found": "ISBN not found (Open Library, Google Books)",
        "lookup_http": "{source} answered {code}",
        "lookup_unreachable": "Cannot reach {source}: {err}",
        "lookup_unreadable": "Unreadable answer from {source}: {err}",
        "duplicate_id": "already in the library: {key}",
        "doi_not_found": "DOI not found",
        "doi_no_bibtex": "doi.org did not return BibTeX",
        "one_entry_required": "Exactly one BibTeX entry is required",
        "key_taken": "The key “{key}” is already used",
        "pdf_not_found": "No PDF for this reference",
        "pdf_too_big": "PDF too big ({mb} MB max)",
        "not_a_pdf": "This file is not a PDF",
        "level_invalid": "Invalid level (none, read or write)",
        "last_admin": "At least one active administrator must remain",
        "self_demote": "You cannot remove your own administrator rights",
        "self_delete": "You cannot delete your own account",
        "user_not_found": "User not found",
        "user_id_not_found": "User {id} not found",
        "role_invalid": "Invalid role",
        "tag_not_found": "Tag not found",
        "choose_tag_and_user": "Choose at least one tag and one account",
        "bib_unreadable": "Unreadable BibTeX: {err}",
        "key_invalid": "Invalid BibTeX key: “{key}” (no space nor , {{ }} ( ) \" # % ' = \\ ~)",
        "type_invalid": "Invalid entry type: “{type}”",
        "export_header": "VibeRef export of {date}: {n} reference(s)",
        "comment_empty": "The comment is empty",
        "comment_too_long": "The comment is too long ({n} characters max)",
        "comment_not_found": "Comment not found",
        "comment_forbidden": "You can only change your own comments",
        "group_name_invalid": "Invalid group name (1 to 60 characters)",
        "group_exists": "A group with this name already exists",
        "group_not_found": "Group not found",
        "not_tag_manager": "You do not manage this tag",
        "link_not_found": "Unknown export link",
        "link_expired": "This export link has expired",
        "duration_invalid": "Invalid duration (1 to 3650 days, or permanent)",
    },
    "fr": {
        "csrf_missing": "En-tête X-Requested-With: viberef manquant",
        "not_logged_in": "Non connecté",
        "session_expired": "Session expirée",
        "admin_only": "Réservé aux administrateurs",
        "tag_invalid": "Tag invalide : « {name} » (1 à 50 caractères, sans virgule)",
        "ref_not_found": "Référence introuvable",
        "ref_forbidden": "Droits insuffisants sur cette référence",
        "duplicate_doi": "même DOI que {key}",
        "too_many_attempts": "Trop de tentatives, réessayez dans quelques minutes",
        "bad_credentials": "Identifiant ou mot de passe incorrect",
        "registration_closed": "Les inscriptions sont fermées : demandez un compte à un administrateur",
        "username_taken": "Ce nom d'utilisateur existe déjà",
        "username_invalid": "Nom d'utilisateur : 2 à 32 caractères (lettres, chiffres, . _ -)",
        "password_too_short": "Mot de passe : au moins {n} caractères",
        "current_password_wrong": "Mot de passe actuel incorrect",
        "bib_too_big": "Fichier .bib trop gros (20 Mo max)",
        "no_entries": "Aucune entrée BibTeX trouvée",
        "doi_disabled": "La recherche en ligne (DOI, arXiv, PubMed, ISBN) est désactivée",
        "id_invalid": "Identifiant non reconnu : attendu un DOI, un identifiant arXiv, un PubMed ID (PMID) ou un ISBN",
        "arxiv_not_found": "Identifiant arXiv introuvable",
        "pmid_not_found": "PubMed ID introuvable",
        "isbn_not_found": "ISBN introuvable (Open Library, Google Books)",
        "lookup_http": "{source} a répondu {code}",
        "lookup_unreachable": "Impossible de joindre {source} : {err}",
        "lookup_unreadable": "Réponse de {source} illisible : {err}",
        "duplicate_id": "déjà dans la bibliothèque : {key}",
        "doi_not_found": "DOI introuvable",
        "doi_no_bibtex": "doi.org n'a pas renvoyé de BibTeX",
        "one_entry_required": "Il faut exactement une entrée BibTeX",
        "key_taken": "La clé « {key} » est déjà utilisée",
        "pdf_not_found": "Pas de PDF pour cette référence",
        "pdf_too_big": "PDF trop gros ({mb} Mo max)",
        "not_a_pdf": "Ce fichier n'est pas un PDF",
        "level_invalid": "Niveau invalide (none, read ou write)",
        "last_admin": "Il doit rester au moins un administrateur actif",
        "self_demote": "Vous ne pouvez pas retirer vos propres droits d'administrateur",
        "self_delete": "Vous ne pouvez pas supprimer votre propre compte",
        "user_not_found": "Utilisateur introuvable",
        "user_id_not_found": "Utilisateur {id} introuvable",
        "role_invalid": "Rôle invalide",
        "tag_not_found": "Tag introuvable",
        "choose_tag_and_user": "Choisissez au moins un tag et un compte",
        "bib_unreadable": "BibTeX illisible : {err}",
        "key_invalid": "Clé BibTeX invalide : « {key} » (pas d'espace ni de , {{ }} ( ) \" # % ' = \\ ~)",
        "type_invalid": "Type d'entrée invalide : « {type} »",
        "export_header": "Export VibeRef du {date} : {n} référence(s)",
        "comment_empty": "Le commentaire est vide",
        "comment_too_long": "Commentaire trop long ({n} caractères max)",
        "comment_not_found": "Commentaire introuvable",
        "comment_forbidden": "Vous ne pouvez modifier que vos propres commentaires",
        "group_name_invalid": "Nom de groupe invalide (1 à 60 caractères)",
        "group_exists": "Un groupe porte déjà ce nom",
        "group_not_found": "Groupe introuvable",
        "not_tag_manager": "Vous n'êtes pas responsable de ce tag",
        "link_not_found": "Lien d'export inconnu",
        "link_expired": "Ce lien d'export a expiré",
        "duration_invalid": "Durée invalide (1 à 3650 jours, ou permanente)",
    },
}

current_lang: ContextVar[str] = ContextVar("current_lang", default=DEFAULT_LANG)


def pick_lang(explicit: Optional[str], accept_language: Optional[str]) -> str:
    """X-Lang wins, then the first supported language of Accept-Language."""
    candidates = []
    if explicit:
        candidates.append(explicit)
    if accept_language:
        for part in accept_language.split(","):
            candidates.append(part.split(";")[0])
    for c in candidates:
        code = c.strip().lower()[:2]
        if code in MESSAGES:
            return code
    return DEFAULT_LANG


def t(message_key: str, /, **kwargs) -> str:
    lang = current_lang.get()
    template = MESSAGES.get(lang, {}).get(message_key) or MESSAGES[DEFAULT_LANG].get(message_key) or message_key
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template
