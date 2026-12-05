# VibeRef

Self-hosted shared bibliography: BibTeX references, tags, PDFs, accounts, and access rights per tag. It runs as one small container (Python + SQLite) on a Raspberry Pi (arm64) or a PC (amd64). The interface is available in English and French, with a light, dark (VS Code "Dark Modern") or automatic theme.

**Disclaimer**: this app was entirely developed using Anthropic Claude, hence the name **VibeRef**.

## Install

```bash
cd viberef                     # the project folder
mkdir -p data references       # create the folders yourself, owned by your user (uid 1000 by default)
docker compose up -d --build
docker compose logs viberef | grep "Admin account"   # username + password generated at first start
```

Then open `http://<pi-address>:8000`, log in as `admin`, and change the password in **My account**.

The generated password is printed **only once**, at the very first start (when the database has no administrator yet). If `VIBEREF_ADMIN_PASSWORD` is set in `.env`, that password is used instead and nothing is printed. Lost the password? Reset it:

```bash
docker compose exec viberef python -m biblio.reset_password            # prints a new random password for "admin"
docker compose exec viberef python -m biblio.reset_password alice 'a-new-password'
```

The build takes about a minute on a Pi 4 or 5. Every dependency exists as a prebuilt arm64 package, so nothing is compiled.

To change the settings: `cp .env.example .env`, edit `.env`, then run `docker compose up -d` again.

| Variable | Default | Purpose |
|---|---|---|
| `VIBEREF_PORT` | `8000` | port published on the host |
| `VIBEREF_DATA_PATH` | `./data` | host folder for the database |
| `VIBEREF_REFERENCES_PATH` | `./references` | host folder for `library.bib` and the PDFs |
| `PUID` / `PGID` | `1000` | user running the app (`id -u` / `id -g` on the Pi); it must be able to write in both folders |
| `VIBEREF_ADMIN_USER` | `admin` | name of the first administrator |
| `VIBEREF_ADMIN_PASSWORD` | *(empty)* | only used when no active administrator exists. Empty = random password printed in the logs |
| `VIBEREF_ALLOW_REGISTRATION` | `false` | `true` = anybody can create an account from the login page |
| `VIBEREF_MAX_PDF_MB` | `250` | maximum size of a PDF |
| `VIBEREF_DOI_LOOKUP` | `true` | add references by identifier, looked up online: DOI (doi.org), arXiv (arXiv API), PubMed ID (NCBI E-utilities), ISBN (Open Library, then Google Books) |
| `VIBEREF_SECURE_COOKIES` | `false` | set to `true` behind an HTTPS reverse proxy |

## Files on the Pi

There is no Docker volume: everything is in plain folders next to `docker-compose.yml`, so `docker compose down && docker compose up -d` keeps all the data.

```
viberef/
├── data/
│   └── viberef.sqlite        # accounts, tags, access rights, read marks (the source of truth)
└── references/
    ├── library.bib           # every reference, rewritten after each change
    └── pdf/
        ├── Dupont2020.pdf    # PDFs named after the BibTeX key
        └── …
```

- **`references/library.bib`** is a read-only copy of the whole library, compatible with JabRef: the tags are in `groups`, and the PDF is linked with `file = {:pdf/<key>.pdf:PDF}`. You can open it directly in JabRef, or use it in LaTeX. It is rewritten about one second after each change, so edits made in this file are lost: edit the references in VibeRef.
- **`references/pdf/`** holds the PDFs, named after the BibTeX key (`<key>-<id>.pdf` if two keys give the same file name). When a key changes, its PDF is renamed.
- The app runs as `PUID:PGID` (1000:1000 by default), never as root, so the files it writes belong to that user. **Create the two folders before the first start** (`mkdir -p data references`). If Docker creates them for you, they belong to root and the app cannot write in them: fix it with `sudo chown -R 1000:1000 data references` (or your own `id -u`:`id -g`). The `pdf/` sub-folder is created by the app.

To put the references somewhere else (a NAS share, for example), set `VIBEREF_REFERENCES_PATH=/mnt/nas/viberef/references` in `.env`; that folder must be writable by `PUID:PGID` too.

**Code changes**: `docker-compose.yml` also mounts `./app` into the container (read-only), so the running app uses the code of this folder, not a copy frozen in the image:

| what changed | what to do |
|---|---|
| `app/static/` (CSS, JS, translations) | reload the page (the CSS / JS addresses change with their content, no cache problem) |
| `app/biblio/` (Python) | `docker compose restart viberef` (a few seconds) |
| `app/requirements.txt` or `Dockerfile` | `docker compose up -d --build` |

The files of `app/` must be readable by `PUID:PGID` (they are when you cloned the repository with that user).

**Backup**: stop the app (`docker compose stop`), copy `data/` and `references/`, then start it again (`docker compose start`). To back up without stopping:

```bash
docker compose exec viberef python -c "import sqlite3; s=sqlite3.connect('/data/viberef.sqlite'); d=sqlite3.connect('/data/backup.sqlite'); s.backup(d)"
tar czf viberef-backup.tgz data/backup.sqlite references
```

### Coming from an earlier version (Docker volume)

Earlier versions kept the data in the Docker volume `biblio_biblio-data`. To move it to the folders:

```bash
docker compose down
mkdir -p data references
docker run --rm -v biblio_biblio-data:/from -v "$PWD/data":/to alpine cp -a /from/. /to/
sudo chown -R 1000:1000 data references    # the copy belongs to root; use your PUID:PGID
docker compose up -d --build
```

At start, VibeRef renames `biblio.sqlite` to `viberef.sqlite`, and moves the old `data/pdf/<id>.pdf` files to `references/pdf/<key>.pdf`. Once everything is checked, the volume can be removed with `docker volume rm biblio_biblio-data`.

## Features

- **Add references**: import a `.bib` file (JabRef, Zotero, Mendeley…), paste BibTeX, or give an **identifier**: a DOI, an arXiv id (`1706.03762`, `arXiv:1706.03762v5`, `hep-th/9901001`), a PubMed ID (`PMID 31452104`) or an ISBN (`978-0-262-03561-3`) — plain or as a URL (doi.org, arxiv.org, pubmed). The kind is recognised automatically. arXiv papers get `eprint`, `archivePrefix` and `primaryClass` (`@misc` for a preprint, `@article` when arXiv gives a journal reference); a PMID with a DOI is completed through doi.org and keeps its `pmid`; an ISBN gives a `@book`. The tags you type are applied to the whole batch. Duplicates (same DOI, or same arXiv id / PMID / ISBN for an identifier) are skipped, and a key that is already used gets a letter like in JabRef (`Dupont2020a`, `Dupont2020b`…). With an identifier, the key is built like JabRef's default pattern: last name of the first author + year (`Dupont2020`, accents removed).
- **Import PDFs** (on the *Add* page): drop or choose several PDFs at once; each one is attached to the reference whose BibTeX key is the file name (`Dupont2020.pdf` → `Dupont2020`, case ignored; the file-name form of keys with special characters is accepted too, e.g. `Smith_2020_a.pdf` → `Smith:2020/a`). A preview shows the match and status of each file before sending; references that already have a PDF are skipped unless "replace existing PDFs" is ticked.
- **List**:
  - columns Read, PDF, **Link**, Year, Authors, Title, Tags, Key, **Added by** and date added. The link opens the DOI, or the `url` field when there is no DOI;
  - the **Columns** menu chooses which columns are shown (the title always is);
  - **Per page** (10, 25, 50, 100 or 200), below the table;
  - these two settings are kept per browser;
  - full-text search, which also covers the name of the person who added the reference;
  - a **tag column** on the left (like the groups panel of JabRef): one line per tag with its number of references; click to filter on one or several tags (*at least one* or *all*), plus "untagged", "with PDF" / "without PDF" and "read" / "unread". Its default width fits the longest tag; drag the bar between the column and the table to resize it (remembered by the browser), double-click the bar to fit the longest tag again. On a narrow screen the column goes above the table;
  - sort by clicking the column headers.
- **Read / unread**: one checkbox per reference, **personal to each account**: what you tick is only visible to you. It can be ticked in the list, on the reference page, or for a batch.
- **Batch actions**: check references (the header box checks every reference displayed, on all pages), then tag, untag, mark read or unread, export or delete them at once. Deleting only affects the references you added (all of them for an admin), and also removes their PDFs.
- **`.bib` export**: of what is displayed, or only of the checked references. Entries used as `crossref` are added when you can access them.
- **Tags ↔ `groups` field**: like in JabRef, the tags of a reference are written in its BibTeX as `groups = {conference, review}`, in exports and on the reference page. When importing, a `groups` field becomes tags. On the reference page, editing the `groups` line of the BibTeX changes the tags; removing the line leaves them unchanged.
- **Tag menus**: wherever tags are assigned or removed (reference page, batch action, import forms), a framed drop-down like the language / theme menus lists the existing tags with their colours; type to filter it or to create a new tag (Enter).
- **Discussion** (reference page, right of the BibTeX): comments seen by everyone who can read the reference, and **personal notes** (🔒) seen only by their author. Each person has a colour, like the tags. Authors can edit or delete their messages; administrators can delete any comment. Enter sends, Shift+Enter starts a new line.
- **Notifications** (bell left of the language menu): what the others did on the references you can see — added, edited, tags changed, PDF added, commented. A badge counts what you have not seen yet; it is refreshed every minute and cleared when you open the menu. *Delete notifications*, at the bottom of the list, empties it (for you only). Notifications older than 60 days are not shown.
- **Export links**: a secret address such as `http://pi:8000/export/<token>.bib` that serves a `.bib` **without login** (Overleaf, JabRef, a LaTeX build…). Create one from the list (*Export link…*, uses the current tag filter) or in *My account*, with a validity of 1, 7, 30, 90 or 365 days, or **permanent**. Its content is computed at each download from what its creator can see *today*, filtered by its tags. *My account* lists your links (expiry, last use) and revokes them.
- **Reference page**: its address is `#/ref/<BibTeX key>` (e.g. `http://pi:8000/#/ref/Dupont2020`), so it can be bookmarked or shared; it follows a key change. Its PDF opens at `/pdf/<BibTeX key>.pdf` (e.g. `http://pi:8000/pdf/Dupont2020.pdf`, add `?download=1` to download it). Read checkbox, tags, PDF (open, preview in a window over the page, download, replace by drag and drop, delete), BibTeX (copy, edit), delete.
- **Administration**:
  - **Access by tag**: a tag × account grid where each cell goes from "—" to "Read" then "Write". Buttons apply a level to every account at once, and a form handles *several tags × several accounts*.
  - **Accounts**: create (with a generated password), role, enable or disable, new password, delete.
  - **Groups**: named sets of accounts (e.g. *Field team*, *Reading club*). A group gets access to tags like an account — it has its own columns in the access grid and in the *several tags × several accounts* form — and every member gets that access.
  - **Tags**: rename, merge (by renaming to an existing name, which keeps the access rights, group rights and managers), delete, and choose the tag's **managers**.
- **Tag managers** (non-admin accounts chosen by an admin): they get *Write* on their tags and a **My tags** page where they give or remove Read / Write on those tags to accounts and groups. To do so they see the list of active accounts (username and full name only — no e-mail, role or rights) and the names of the groups.
- **Language**: drop-down menu 🌐 at the top right. *Auto* (the default) follows the language of the system or browser, and falls back to English when VibeRef does not have it. Server error messages follow the chosen language too.
- **Theme**: drop-down menu next to it, with *Auto* (follows the system), *Light* or *Dark*. The dark theme uses the VS Code "Dark Modern" colors. Both choices are kept per browser.

## Who sees what

| | view, download, export | edit BibTeX, tags, PDF | delete the reference |
|---|---|---|---|
| administrator | all | all | all |
| the person who added it | own references | own references | own references |
| tag with **Read** | ✓ | – | – |
| tag with **Write** | ✓ | ✓ | – |
| manager of the tag | ✓ | ✓ | – |

Access through a group counts like a personal one; when several apply (personal, groups, manager), the highest wins. Comments need read access.

A reference you cannot access answers "not found", as if it did not exist. The server enforces this rule on the whole API. Adding a tag to a reference shares it with the accounts that have access to that tag. The Read checkbox only needs read access.

The `references/library.bib` file on the Pi contains every reference, whatever the access rights: only give access to that folder to people who may see the whole library.

## Adding a language

- **Interface**: copy the `en` block of `app/static/i18n.js`, translate the strings, and add the block under its code (e.g. `es`). The language menu offers it right away, and *Auto* picks it for systems in that language.
- **Server messages**: do the same in `app/biblio/i18n.py`. A missing key is shown in English.

## API

The JSON API is documented at `/api/docs`. Requests that change something must send the header `X-Requested-With: viberef`. Export can be scripted with the session cookie: `GET /api/export?tag=gnn&tag=phd&match=all`, or without login through an export link (`GET /export/<token>.bib`).

## Development

```bash
cd app
pip install -r requirements.txt pytest httpx
VIBEREF_DATA_DIR=./data VIBEREF_REFERENCES_DIR=./references uvicorn biblio.main:app --reload
pytest
```
