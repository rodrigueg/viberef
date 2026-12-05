import os
import tempfile

DATA = tempfile.mkdtemp()
REFS = tempfile.mkdtemp()
os.environ["VIBEREF_DATA_DIR"] = DATA
os.environ["VIBEREF_REFERENCES_DIR"] = REFS
os.environ["VIBEREF_ADMIN_USER"] = "admin"
os.environ["VIBEREF_ADMIN_PASSWORD"] = "admin-password"
os.environ["BIBLIO_ALLOW_REGISTRATION"] = "true"
os.environ["BIBLIO_MAX_PDF_MB"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from biblio import storage  # noqa: E402
from biblio.main import app  # noqa: E402

H = {"X-Requested-With": "viberef"}

BIB = r"""
@article{Dupont2020,
  author = {Dupont, Jean and M{\"u}ller, Fran{\c c}ois},
  title = {A {GNN} approach to leptospirosis},
  journal = {Journal of Tests}, year = 2020, doi = {10.1000/abc},
}
@inproceedings{Martin2021, author = {Martin, Anne}, title = {Graphs everywhere},
  crossref = {Proc2021}, year = {2021}}
@proceedings{Proc2021, title = {Proceedings of Things}, year = {2021}}
"""

PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def client(username=None, password=None):
    c = TestClient(app)
    c.__enter__()  # run startup
    if username:
        r = c.post("/api/login", json={"username": username, "password": password}, headers=H)
        assert r.status_code == 200, r.text
    return c


def test_full_flow():
    admin = client("admin", "admin-password")

    # CSRF header required
    assert admin.post("/api/logout").status_code == 403

    # accounts
    for name in ("alice", "bob"):
        r = admin.post("/api/admin/users", json={"username": name, "password": name + "-secret1"}, headers=H)
        assert r.status_code == 200, r.text
    users = {u["username"]: u for u in admin.get("/api/admin/users").json()}
    alice_id, bob_id = users["alice"]["id"], users["bob"]["id"]
    assert admin.post("/api/admin/users", json={"username": "alice", "password": "xxxxxxxxx"}, headers=H).status_code == 409

    alice = client("alice", "alice-secret1")
    bob = client("bob", "bob-secret1")

    # alice imports a .bib with tags
    r = alice.post("/api/refs/import", files={"file": ("x.bib", BIB.encode(), "text/plain")},
                   data={"tags": "Lepto, thesis"}, headers=H)
    assert r.status_code == 200, r.text
    res = r.json()
    assert len(res["created"]) == 3 and not res["errors"]
    ids = {c["citekey"]: c["id"] for c in res["created"]}

    # duplicate DOI is skipped, duplicate key renamed
    r = alice.post("/api/refs/import-text", json={"bibtex": BIB, "tags": []}, headers=H).json()
    assert len(r["skipped"]) == 1 and len(r["created"]) == 2
    assert all(c["renamed"] for c in r["created"])

    refs = alice.get("/api/refs").json()
    assert len(refs) == 5
    d = next(x for x in refs if x["citekey"] == "Dupont2020")
    assert d["tags"] == ["lepto", "thesis"] and d["authors"] == "Jean Dupont; François Müller"
    assert d["access"] == "owner"

    # only Dupont2020 keeps the shared tags
    for key in ("Martin2021", "Proc2021"):
        assert alice.put(f"/api/refs/{ids[key]}/tags", json={"tags": ["other"]}, headers=H).status_code == 200

    # bob sees nothing, hidden refs answer 404
    assert bob.get("/api/refs").json() == []
    assert bob.get(f"/api/refs/{ids['Dupont2020']}").status_code == 404
    assert bob.get(f"/api/refs/{ids['Dupont2020']}/pdf").status_code == 404

    # admin gives bob read access to "lepto"
    assert admin.put("/api/admin/grants", json={"user_id": bob_id, "tag": "LEPTO", "level": "read"}, headers=H).status_code == 200
    seen = bob.get("/api/refs").json()
    assert [x["citekey"] for x in seen] == ["Dupont2020"] and seen[0]["access"] == "read"
    rid = ids["Dupont2020"]
    assert bob.put(f"/api/refs/{rid}/tags", json={"tags": ["x"]}, headers=H).status_code == 403
    assert bob.delete(f"/api/refs/{rid}", headers=H).status_code == 403

    # PDF: alice uploads, bob reads, junk refused, size limit
    assert alice.put(f"/api/refs/{rid}/pdf", files={"file": ("a.txt", b"hello", "text/plain")}, headers=H).status_code == 400
    assert alice.put(f"/api/refs/{rid}/pdf", files={"file": ("big.pdf", PDF + b"0" * 1_100_000, "application/pdf")}, headers=H).status_code == 413
    r = alice.put(f"/api/refs/{rid}/pdf", files={"file": ("paper.pdf", PDF, "application/pdf")}, headers=H)
    assert r.status_code == 200, r.text
    r = bob.get(f"/api/refs/{rid}/pdf")
    assert r.status_code == 200 and r.content == PDF and r.headers["content-type"] == "application/pdf"
    assert "attachment" in bob.get(f"/api/refs/{rid}/pdf?download=1").headers["content-disposition"]
    assert bob.delete(f"/api/refs/{rid}/pdf", headers=H).status_code == 403

    # write access through bulk grant on several tags
    r = admin.post("/api/admin/grants/bulk", json={"user_ids": [bob_id], "tags": ["thesis", "new-topic"], "level": "write"}, headers=H)
    assert r.status_code == 200, r.text
    assert bob.put(f"/api/refs/{rid}/tags", json={"tags": ["lepto", "thesis", "gnn"]}, headers=H).json()["tags"] == ["gnn", "lepto", "thesis"]
    edited = bob.get(f"/api/refs/{rid}").json()["bibtex"].replace("A {GNN} approach", "A better {GNN} approach")
    r = bob.put(f"/api/refs/{rid}/bibtex", json={"bibtex": edited}, headers=H)
    assert r.status_code == 200 and r.json()["title"].startswith("A better GNN"), r.text
    assert bob.delete(f"/api/refs/{rid}", headers=H).status_code == 403  # only owner/admin

    # key clash on edit
    clash = edited.replace("@article{Dupont2020", "@article{Martin2021")
    assert bob.put(f"/api/refs/{rid}/bibtex", json={"bibtex": clash}, headers=H).status_code in (404, 409)

    # export: filtered ids, crossref parent added, hidden ids ignored
    r = alice.post("/api/export", json={"ids": [ids["Martin2021"]]}, headers=H)
    assert r.status_code == 200
    text = r.text
    assert "@inproceedings{Martin2021," in text and "@proceedings{Proc2021," in text
    r = bob.post("/api/export", json={"ids": [ids["Martin2021"], rid]}, headers=H).text
    assert "Martin2021" not in r and "Dupont2020" in r
    r = alice.get("/api/export", params={"tag": ["lepto", "thesis"], "match": "all"})
    assert r.text.count("\n@") == 1 and "Dupont2020" in r.text

    # bulk tags
    r = alice.post("/api/refs/bulk-tags", json={"ids": list(ids.values()), "add": ["batch"], "remove": ["thesis"]}, headers=H).json()
    assert r == {"changed": 3, "refused": 0}
    assert bob.post("/api/refs/bulk-tags", json={"ids": [ids["Martin2021"]], "add": ["x"]}, headers=H).json()["refused"] == 1

    # tags list
    names = [t["name"] for t in bob.get("/api/tags").json()]
    assert "lepto" in names and "new-topic" in names and "batch" in names

    # admin: rename/merge tag keeps rights
    tags = {t["name"]: t for t in admin.get("/api/admin/tags").json()["tags"]}
    r = admin.put(f"/api/admin/tags/{tags['gnn']['id']}", json={"name": "lepto"}, headers=H).json()
    assert r["merged"] is True
    tags = {t["name"]: t for t in admin.get("/api/admin/tags").json()["tags"]}
    assert "gnn" not in tags and tags["lepto"]["grants"][str(bob_id)] == "read"

    # revoke -> bob loses access
    admin.post("/api/admin/grants/bulk", json={"user_ids": [bob_id], "tags": ["lepto", "thesis", "batch", "new-topic"], "level": "none"}, headers=H)
    assert bob.get("/api/refs").json() == []

    # deactivate bob -> session dropped
    assert admin.put(f"/api/admin/users/{bob_id}", json={"active": False}, headers=H).status_code == 200
    assert bob.get("/api/me").status_code == 401
    assert TestClient(app).post("/api/login", json={"username": "bob", "password": "bob-secret1"}, headers=H).status_code == 401

    # last admin protections
    admin_id = users["admin"]["id"]
    assert admin.put(f"/api/admin/users/{admin_id}", json={"role": "user"}, headers=H).status_code == 409
    assert admin.delete(f"/api/admin/users/{admin_id}", headers=H).status_code == 409
    assert alice.get("/api/admin/users").status_code == 403

    # password change
    assert alice.put("/api/me/password", json={"current": "wrong", "new": "whatever123"}, headers=H).status_code == 400
    assert alice.put("/api/me/password", json={"current": "alice-secret1", "new": "alice-secret2"}, headers=H).status_code == 200
    client("alice", "alice-secret2")

    # delete reference removes the PDF file
    assert alice.delete(f"/api/refs/{rid}", headers=H).status_code == 200
    assert "Dupont2020.pdf" not in os.listdir(os.path.join(REFS, "pdf"))

    # deleting alice keeps her references (visible to admin)
    alice_refs = len(admin.get("/api/refs").json())
    assert admin.delete(f"/api/admin/users/{alice_id}", headers=H).status_code == 200
    assert len(admin.get("/api/refs").json()) == alice_refs


def test_registration_and_throttle():
    c = client()
    r = c.post("/api/register", json={"username": "carol", "password": "carol-pass1"}, headers=H)
    assert r.status_code == 200 and r.json()["role"] == "user"
    assert c.get("/api/refs").json() == []
    t = TestClient(app)
    codes = [t.post("/api/login", json={"username": "carol", "password": "bad"}, headers=H).status_code for _ in range(9)]
    assert codes[-1] == 429


def test_bad_bibtex():
    c = client("admin", "admin-password")
    r = c.post("/api/refs/import-text", json={"bibtex": "not bibtex at all"}, headers=H)
    assert r.status_code == 400
    r = c.post("/api/refs/import-text", json={"bibtex": "@article{bad key, title={x}}"}, headers=H)
    assert r.status_code in (200, 400)


def test_bulk_delete():
    admin = client("admin", "admin-password")
    admin.post("/api/admin/users", json={"username": "dan", "password": "dan-secret1"}, headers=H)
    admin.post("/api/admin/users", json={"username": "eve", "password": "eve-secret1"}, headers=H)
    dan, eve = client("dan", "dan-secret1"), client("eve", "eve-secret1")
    bib = "@misc{d1, title={a}}\n@misc{d2, title={b}}\n@misc{d3, title={c}}"
    ids = [c["id"] for c in dan.post("/api/refs/import-text", json={"bibtex": bib, "tags": ["shared-del"]}, headers=H).json()["created"]]
    dan.put(f"/api/refs/{ids[0]}/pdf", files={"file": ("p.pdf", PDF, "application/pdf")}, headers=H)
    eve_id = next(u["id"] for u in admin.get("/api/admin/users").json() if u["username"] == "eve")
    admin.put("/api/admin/grants", json={"user_id": eve_id, "tag": "shared-del", "level": "write"}, headers=H)
    # eve can write but not delete
    assert eve.post("/api/refs/bulk-delete", json={"ids": ids}, headers=H).json()["deleted"] == 0
    r = dan.post("/api/refs/bulk-delete", json={"ids": ids[:2] + [999999]}, headers=H).json()
    assert r["deleted"] == 2 and r["refused"] == 1
    assert "d1.pdf" not in os.listdir(os.path.join(REFS, "pdf"))
    assert [x["id"] for x in dan.get("/api/refs").json()] == [ids[2]]


def test_read_flag_is_per_user():
    admin = client("admin", "admin-password")
    admin.post("/api/admin/users", json={"username": "fred", "password": "fred-secret1"}, headers=H)
    fred = client("fred", "fred-secret1")
    rid = fred.post("/api/refs/import-text", json={"bibtex": "@misc{readme1, title={r}}", "tags": []}, headers=H).json()["created"][0]["id"]
    assert fred.get(f"/api/refs/{rid}").json()["read"] is False
    assert fred.put(f"/api/refs/{rid}/read", json={"read": True}, headers=H).status_code == 200
    assert next(r for r in fred.get("/api/refs").json() if r["id"] == rid)["read"] is True
    assert next(r for r in admin.get("/api/refs").json() if r["id"] == rid)["read"] is False   # personal to each account
    assert next(r for r in fred.get("/api/refs").json() if r["id"] == rid)["owner"] == "fred"
    fred.put(f"/api/refs/{rid}/read", json={"read": False}, headers=H)
    assert fred.get(f"/api/refs/{rid}").json()["read"] is False


def test_bulk_read_and_i18n():
    admin = client("admin", "admin-password")
    ids = [c["id"] for c in admin.post("/api/refs/import-text", json={"bibtex": "@misc{br1, title={a}}\n@misc{br2, title={b}}", "tags": []}, headers=H).json()["created"]]
    assert admin.post("/api/refs/bulk-read", json={"ids": ids + [999999], "read": True}, headers=H).json()["changed"] == 2
    assert all(r["read"] for r in admin.get("/api/refs").json() if r["id"] in ids)
    admin.post("/api/refs/bulk-read", json={"ids": ids[:1], "read": False}, headers=H)
    assert [r["read"] for r in admin.get("/api/refs").json() if r["id"] in ids] == [True, False]  # newest first
    # messages follow X-Lang, then Accept-Language
    c = TestClient(app)
    bad = {"username": "nobody", "password": "x"}
    assert c.post("/api/login", json=bad, headers={**H, "X-Lang": "en"}).json()["detail"] == "Wrong username or password"
    assert c.post("/api/login", json=bad, headers={**H, "Accept-Language": "fr-FR,fr;q=0.9"}).json()["detail"].startswith("Identifiant")
    r = admin.post("/api/refs/import-text", json={"bibtex": "@article{k1, title={x}}\n@article{k1, title={y}}"}, headers={**H, "X-Lang": "en"}).json()
    assert len(r["created"]) == 2 and r["created"][1]["renamed"]
    r = admin.post("/api/refs/import-text", json={"bibtex": "nothing here"}, headers={**H, "X-Lang": "en"}).json()
    assert r["detail"] == "No BibTeX entry found"
    assert c.post("/api/logout").json()["detail"].startswith("Missing")


def test_groups_field_like_jabref():
    admin = client("admin", "admin-password")
    bib = "@article{grp1, title={With groups}, groups={Conference, PhD}}"
    r = admin.post("/api/refs/import-text", json={"bibtex": bib, "tags": ["review"]}, headers=H).json()
    rid = r["created"][0]["id"]
    ref = admin.get(f"/api/refs/{rid}").json()
    assert ref["tags"] == ["conference", "phd", "review"]
    assert "groups" not in ref["fields"]                      # stored as tags, not as a field
    assert "groups = {conference, phd, review}" in ref["bibtex"]
    text = admin.post("/api/export", json={"ids": [rid]}, headers=H).text
    assert "groups = {conference, phd, review}" in text
    # editing the groups line changes the tags
    edited = ref["bibtex"].replace("{conference, phd, review}", "{phd, workshop}")
    assert admin.put(f"/api/refs/{rid}/bibtex", json={"bibtex": edited}, headers=H).json()["tags"] == ["phd", "workshop"]
    # without a groups line the tags are kept
    no_groups = "\n".join(l for l in edited.splitlines() if not l.strip().startswith("groups"))
    assert admin.put(f"/api/refs/{rid}/bibtex", json={"bibtex": no_groups}, headers=H).json()["tags"] == ["phd", "workshop"]


def test_link_prefers_doi():
    admin = client("admin", "admin-password")
    bib = ("@misc{lk1, title={a}, url={https://example.org/a}, doi={10.1000/xyz}}\n"
           "@misc{lk2, title={b}, url={https://example.org/b}}\n@misc{lk3, title={c}, url={javascript:alert(1)}}")
    admin.post("/api/refs/import-text", json={"bibtex": bib}, headers=H)
    links = {r["citekey"]: r["link"] for r in admin.get("/api/refs").json() if r["citekey"].startswith("lk")}
    assert links == {"lk1": "https://doi.org/10.1000/xyz", "lk2": "https://example.org/b", "lk3": None}


def test_files_on_disk():
    """references/pdf/<key>.pdf and references/library.bib (JabRef style, with groups and file)."""
    admin = client("admin", "admin-password")
    r = admin.post("/api/refs/import-text", json={"bibtex": "@article{Disk2024, title={On disk}, year={2024}}", "tags": ["phd"]}, headers=H).json()
    rid = r["created"][0]["id"]
    assert admin.put(f"/api/refs/{rid}/pdf", files={"file": ("x.pdf", PDF, "application/pdf")}, headers=H).status_code == 200
    assert open(os.path.join(REFS, "pdf", "Disk2024.pdf"), "rb").read() == PDF
    storage.flush_library()
    lib = open(os.path.join(REFS, "library.bib"), encoding="utf-8").read()
    assert "@article{Disk2024," in lib and "groups = {phd}" in lib and "file   = {:pdf/Disk2024.pdf:PDF}" in lib
    # key change renames the PDF
    bib = admin.get(f"/api/refs/{rid}").json()["bibtex"].replace("Disk2024", "Disk2025")
    assert admin.put(f"/api/refs/{rid}/bibtex", json={"bibtex": bib}, headers=H).status_code == 200
    files = os.listdir(os.path.join(REFS, "pdf"))
    assert "Disk2025.pdf" in files and "Disk2024.pdf" not in files
    assert admin.get(f"/api/refs/{rid}/pdf").content == PDF
    # delete removes the file and the entry from library.bib
    admin.delete(f"/api/refs/{rid}", headers=H)
    storage.flush_library()
    assert "Disk2025.pdf" not in os.listdir(os.path.join(REFS, "pdf"))
    assert "Disk2025" not in open(os.path.join(REFS, "library.bib"), encoding="utf-8").read()


def test_migrate_old_pdf_location():
    from biblio import db
    conn = db.connect()
    try:
        cur = conn.execute("INSERT INTO refs (citekey, entry_type, fields, pdf_size, pdf_name) VALUES ('Old2019', 'misc', '{}', 10, 'o.pdf')")
        old_dir = os.path.join(DATA, "pdf")
        os.makedirs(old_dir, exist_ok=True)
        with open(os.path.join(old_dir, f"{cur.lastrowid}.pdf"), "wb") as f:
            f.write(PDF)
        storage.migrate_old_pdfs(conn)
        assert conn.execute("SELECT pdf_file FROM refs WHERE id = ?", (cur.lastrowid,)).fetchone()["pdf_file"] == "Old2019.pdf"
        assert os.path.isfile(os.path.join(REFS, "pdf", "Old2019.pdf")) and not os.path.isdir(old_dir)
    finally:
        conn.close()


def test_index_versioned_assets_and_reset_password(capsys):
    c = client()
    html = c.get("/").text
    assert "/static/style.css?v=" in html and "/static/app.js?v=" in html
    assert c.get("/static/style.css").headers["cache-control"] == "no-cache"
    from biblio import reset_password
    assert reset_password.main(["x", "admin", "brand-new-pass"]) == 0
    assert "brand-new-pass" in capsys.readouterr().out
    client("admin", "brand-new-pass")
    reset_password.main(["x", "admin", "admin-password"])
    assert reset_password.main(["x", "nobody"]) == 1


def test_get_by_key():
    admin = client("admin", "admin-password")
    admin.post("/api/refs/import-text", json={"bibtex": "@misc{Key:With/Slash-2024, title={Slashy}}"}, headers=H)
    r = admin.get("/api/refs/by-key/Key%3AWith%2FSlash-2024")
    assert r.status_code == 200 and r.json()["title"] == "Slashy"
    assert admin.get("/api/refs/by-key/key:with/slash-2024").json()["citekey"] == "Key:With/Slash-2024"  # case-insensitive
    assert admin.get("/api/refs/by-key/Nope").status_code == 404
    admin.post("/api/admin/users", json={"username": "zed", "password": "zed-secret1"}, headers=H)
    assert client("zed", "zed-secret1").get("/api/refs/by-key/Key%3AWith%2FSlash-2024").status_code == 404  # hidden


def test_pdf_by_key():
    admin = client("admin", "admin-password")
    r = admin.post("/api/refs/import-text", json={"bibtex": "@misc{Pdf:Key/2024, title={P}}\n@misc{Plain2024, title={Q}}"}, headers=H).json()
    ids = {c["citekey"]: c["id"] for c in r["created"]}
    for key, rid in ids.items():
        admin.put(f"/api/refs/{rid}/pdf", files={"file": ("x.pdf", PDF, "application/pdf")}, headers=H)
    r = admin.get("/pdf/Plain2024.pdf")
    assert r.status_code == 200 and r.content == PDF and r.headers["content-type"] == "application/pdf"
    assert "inline" in r.headers["content-disposition"]
    assert admin.get("/pdf/plain2024").content == PDF                       # suffix optional, case ignored
    assert admin.get("/pdf/Pdf%3AKey%2F2024.pdf").content == PDF            # key with : and /
    assert "attachment" in admin.get("/pdf/Plain2024.pdf?download=1").headers["content-disposition"]
    assert admin.get("/pdf/Nope.pdf").status_code == 404
    assert TestClient(app).get("/pdf/Plain2024.pdf").status_code == 401     # login required


def test_collaboration():
    admin = client("admin", "admin-password")
    for name in ("cara", "dave", "erin"):
        r = admin.post("/api/admin/users", json={"username": name, "password": name + "-secret1",
                                                 "full_name": name.title()}, headers=H)
        assert r.status_code == 200, r.text
    ids = {u["username"]: u["id"] for u in admin.get("/api/admin/users").json()}
    carol, dave, erin = (client(n, n + "-secret1") for n in ("cara", "dave", "erin"))

    bib = "@article{Collab2024, title={Shared things}, year={2024}}\n@article{Other2024, title={Other}, year={2024}}"
    created = carol.post("/api/refs/import-text", json={"bibtex": bib, "tags": ["reading-club"]}, headers=H).json()["created"]
    rid = next(c["id"] for c in created if c["citekey"] == "Collab2024")
    carol.put(f"/api/refs/{created[1]['id']}/tags", json={"tags": ["field-team"]}, headers=H)

    # a group gets read access to the tag: dave sees the reference
    g = admin.post("/api/admin/groups", json={"name": "Reading club"}, headers=H).json()["id"]
    assert admin.post("/api/admin/groups", json={"name": "reading CLUB"}, headers=H).status_code == 409
    admin.put(f"/api/admin/groups/{g}", json={"members": [ids["dave"]]}, headers=H)
    assert dave.get(f"/api/refs/{rid}").status_code == 404
    assert admin.put("/api/admin/grants", json={"group_id": g, "tag": "reading-club", "level": "read"}, headers=H).status_code == 200
    assert dave.get(f"/api/refs/{rid}").json()["access"] == "read"
    me = dave.get("/api/me").json()
    assert me["groups"] == ["Reading club"] and {"tag": "reading-club", "level": "read"} in me["grants"]
    assert "reading-club" in [x if isinstance(x, str) else x["name"] for x in dave.get("/api/tags").json()]
    tags = {t["name"]: t for t in admin.get("/api/admin/tags").json()["tags"]}
    assert tags["reading-club"]["group_grants"] == {str(g): "read"}

    # comments: shared ones visible to readers, private notes only to their author
    r = dave.post(f"/api/refs/{rid}/comments", json={"body": "Nice paper"}, headers=H)
    assert r.status_code == 200 and r.json()["mine"]
    cid = r.json()["id"]
    carol.post(f"/api/refs/{rid}/comments", json={"body": "my own note", "private": True}, headers=H)
    assert [c["body"] for c in carol.get(f"/api/refs/{rid}/comments").json()] == ["Nice paper", "my own note"]
    assert [c["body"] for c in dave.get(f"/api/refs/{rid}/comments").json()] == ["Nice paper"]
    assert erin.get(f"/api/refs/{rid}/comments").status_code == 404
    assert carol.put(f"/api/comments/{cid}", json={"body": "edited"}, headers=H).status_code == 403
    assert dave.put(f"/api/comments/{cid}", json={"body": "  "}, headers=H).status_code == 400
    assert dave.put(f"/api/comments/{cid}", json={"body": "Great paper"}, headers=H).json()["body"] == "Great paper"

    # news: carol sees dave's comment, not her own actions; dave sees carol's import
    n = carol.get("/api/news").json()
    assert n["unseen"] == 1 and n["items"][0]["kind"] == "comment" and n["items"][0]["actor"] == "dave"
    carol.post("/api/news/seen", headers=H)
    assert carol.get("/api/news").json()["unseen"] == 0
    kinds = {i["kind"] for i in dave.get("/api/news").json()["items"]}
    assert "added" in kinds
    # deleting my notifications hides them for me only
    assert dave.get("/api/news").json()["items"]
    dave.post("/api/news/clear", headers=H)
    assert dave.get("/api/news").json() | {"seen_at": None} == {"unseen": 0, "items": [], "seen_at": None}
    assert carol.get("/api/news").json()["items"]
    # erin sees nothing of a tag she has no access to
    assert erin.get("/api/news").json()["items"] == []

    # tag manager: erin manages reading-club and gives dave write access
    tid = tags["reading-club"]["id"]
    assert erin.put(f"/api/manage/tags/{tid}/access", json={"user_id": ids["dave"], "level": "write"}, headers=H).status_code == 403
    admin.put(f"/api/admin/tags/{tid}/managers", json={"user_ids": [ids["erin"]]}, headers=H)
    m = erin.get("/api/manage/tags").json()
    assert [t["name"] for t in m["tags"]] == ["reading-club"]
    assert set(m["directory"]["users"][0]) == {"id", "username", "full_name"}  # no e-mail, no role
    assert erin.get(f"/api/refs/{rid}").json()["access"] == "write"  # a manager can write
    assert erin.put(f"/api/manage/tags/{tid}/access", json={"user_id": ids["dave"], "level": "write"}, headers=H).status_code == 200
    assert dave.get(f"/api/refs/{rid}").json()["access"] == "write"
    other = tags["field-team"]["id"]
    assert erin.put(f"/api/manage/tags/{other}/access", json={"user_id": ids["dave"], "level": "read"}, headers=H).status_code == 403
    assert dave.get("/api/manage/tags").json() == {"tags": [], "directory": {}}

    # export links: secret URL, follows the creator's rights, expiry
    link = dave.post("/api/export-links", json={"name": "club", "tags": ["reading-club"], "days": 7}, headers=H).json()
    assert link["expires_at"] and not link["expired"]
    anon = TestClient(app)
    r = anon.get(link["url"])
    assert r.status_code == 200 and "Collab2024" in r.text and "Other2024" not in r.text
    perm = dave.post("/api/export-links", json={"tags": []}, headers=H).json()
    assert perm["expires_at"] is None
    assert dave.post("/api/export-links", json={"days": 0}, headers=H).status_code == 400
    assert anon.get("/export/nope.bib").status_code == 404
    from biblio import db as dbm
    with dbm.connect() as conn:
        conn.execute("UPDATE export_links SET expires_at = '2000-01-01 00:00:00' WHERE id = ?", (link["id"],))
    assert anon.get(link["url"]).status_code == 410
    assert len(dave.get("/api/export-links").json()) == 2
    dave.delete(f"/api/export-links/{perm['id']}", headers=H)
    assert anon.get(perm["url"]).status_code == 404

    # removing dave from the group and the grant: he loses access
    erin.put(f"/api/manage/tags/{tid}/access", json={"user_id": ids["dave"], "level": "none"}, headers=H)
    admin.put(f"/api/admin/groups/{g}", json={"members": []}, headers=H)
    assert dave.get(f"/api/refs/{rid}").status_code == 404

    # merging tags keeps group grants and managers
    admin.put(f"/api/admin/tags/{other}", json={"name": "reading-club"}, headers=H)
    t = {t["name"]: t for t in admin.get("/api/admin/tags").json()["tags"]}["reading-club"]
    assert t["managers"] == [ids["erin"]] and t["group_grants"] == {str(g): "read"}


def test_jabref_keys():
    from biblio.bibtex import generate_key
    assert generate_key({"author": "Dupont, Jean and Martin, Anne", "year": "2020"}) == "Dupont2020"
    assert generate_key({"author": "José Pérez-García", "date": "2018-05-01"}) == "PerezGarcia2018"
    assert generate_key({"author": "M{\\\"u}ller, Hans", "year": "2021"}) == "Muller2021"
    assert generate_key({"author": "{World Health Organization}", "year": "2022"}) == "WorldHealthOrganization2022"
    assert generate_key({"title": "no author"}) == ""
    # taken keys get a, b, c… like JabRef
    admin = client("admin", "admin-password")
    bib = "\n".join("@misc{Same2030, title={T%d}}" % i for i in range(3))
    keys = [c["citekey"] for c in admin.post("/api/refs/import-text", json={"bibtex": bib}, headers=H).json()["created"]]
    assert keys == ["Same2030", "Same2030a", "Same2030b"]


def test_identifier_detection():
    from biblio.lookup import detect, LookupError_
    cases = {
        "10.1371/journal.pntd.0001234": ("doi", "10.1371/journal.pntd.0001234"),
        "https://doi.org/10.1000/ABC": ("doi", "10.1000/ABC"),
        "doi:10.1000/x": ("doi", "10.1000/x"),
        "1706.03762": ("arxiv", "1706.03762"),
        "arXiv:1706.03762v5": ("arxiv", "1706.03762"),
        "https://arxiv.org/abs/2301.01234v2": ("arxiv", "2301.01234"),
        "https://arxiv.org/pdf/2301.01234.pdf": ("arxiv", "2301.01234"),
        "hep-th/9901001": ("arxiv", "hep-th/9901001"),
        "10.48550/arXiv.1706.03762": ("arxiv", "1706.03762"),
        "PMID: 31452104": ("pmid", "31452104"),
        "https://pubmed.ncbi.nlm.nih.gov/31452104/": ("pmid", "31452104"),
        "31452104": ("pmid", "31452104"),
        "978-0-262-03561-3": ("isbn", "9780262035613"),
        "ISBN 0-262-03561-8": ("isbn", "0262035618"),
        "0-8044-2957-X": ("isbn", "080442957X"),
    }
    for text, expected in cases.items():
        assert detect(text) == expected, text
    for bad in ("", "hello", "978-0-262-03561-4", "1234567890123"):
        try:
            detect(bad)
            raise AssertionError(bad)
        except LookupError_:
            pass


def test_identifier_import(monkeypatch):
    import io
    import json as js
    import urllib.request
    from biblio import lookup

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    arxiv_xml = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry><id>http://arxiv.org/abs/1706.03762v7</id><published>2017-06-12T17:57:34Z</published>
      <title>Attention Is All
        You Need</title><summary>We propose 100% attention &amp; more.</summary>
      <author><name>Ashish Vaswani</name></author><author><name>Noam Shazeer</name></author>
      <arxiv:primary_category term="cs.CL"/></entry></feed>"""
    pubmed = {"result": {"uids": ["111"], "111": {"title": "Leptospirosis in islands.", "authors": [
        {"name": "Dupont JM", "authtype": "Author"}, {"name": "Martin A", "authtype": "Author"}],
        "fulljournalname": "PLoS Neglected Tropical Diseases", "pubdate": "2019 Aug 5", "volume": "13",
        "issue": "8", "pages": "e0007-e0009", "articleids": [{"idtype": "pubmed", "value": "111"}]}}}
    openlib = {"ISBN:9780262035613": {"title": "Deep Learning", "authors": [{"name": "Ian Goodfellow"}, {"name": "Yoshua Bengio"}],
                                      "publishers": [{"name": "MIT Press"}], "publish_date": "2016", "number_of_pages": 775}}

    def fake(req, timeout=0):
        url = req.full_url
        if "arxiv.org" in url:
            return Resp(arxiv_xml.encode())
        if "eutils" in url:
            return Resp(js.dumps(pubmed).encode())
        if "openlibrary" in url:
            return Resp(js.dumps(openlib).encode())
        raise AssertionError(url)

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    admin = client("admin", "admin-password")
    r = admin.post("/api/refs/identifier", json={"id": "arXiv:1706.03762v7", "tags": ["to-read"]}, headers=H).json()
    assert r["kind"] == "arxiv" and r["created"][0]["citekey"] == "Vaswani2017"
    bib = admin.get(f"/api/refs/{r['created'][0]['id']}").json()["bibtex"]
    assert "eprint" in bib and "1706.03762" in bib and "Attention Is All You Need" in bib and r"100\% attention \&" in bib
    # same arXiv id again: skipped
    r = admin.post("/api/refs/identifier", json={"id": "https://arxiv.org/abs/1706.03762"}, headers=H).json()
    assert not r["created"] and r["skipped"][0]["citekey"] == "Vaswani2017"

    r = admin.post("/api/refs/identifier", json={"id": "PMID 111"}, headers=H).json()
    ref = admin.get(f"/api/refs/{r['created'][0]['id']}").json()
    assert ref["citekey"] == "Dupont2019" and "Dupont, J. M. and Martin, A." in ref["bibtex"] and "e0007--e0009" in ref["bibtex"]

    r = admin.post("/api/refs/identifier", json={"id": "978-0-262-03561-3"}, headers=H).json()
    ref = admin.get(f"/api/refs/{r['created'][0]['id']}").json()
    assert ref["citekey"] == "Goodfellow2016" and ref["type"] == "book" and "MIT Press" in ref["bibtex"]
    assert admin.post("/api/refs/identifier", json={"id": "nonsense"}, headers=H).status_code == 400
