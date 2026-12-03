import json
import threading

from fastapi.testclient import TestClient

from booklix.downloads import Downloads
from booklix.server import create_app
from booklix.session import MemoryStore


def app(tmp_path, books, **kw):
    return TestClient(create_app(lambda: "utun5", store=MemoryStore(), download_folder=books,
                                 tastes_dir=tmp_path / "cfg", trash_dir=tmp_path / "Lixo", **kw), base_url="http://localhost")


def test_old_install_becomes_first_profile(tmp_path):
    books, cfg = tmp_path / "books", tmp_path / "cfg"
    books.mkdir()
    cfg.mkdir()
    (books / "Autor - Velho.epub").write_bytes(b"x")
    (cfg / "likes.json").write_text(json.dumps({"7": {"id": 7, "title": "Gosto", "likedAt": "2026"}}))
    c = app(tmp_path, books)
    [me] = c.get("/api/profiles").json()
    assert me["name"] == "Eu" and not (cfg / "likes.json").exists()
    assert [b["file"] for b in c.get("/api/library").json()] == ["Autor - Velho.epub"]
    assert c.get("/api/likes", headers={"X-Profile": me["id"]}).json()[0]["id"] == 7


def test_profiles_have_their_own_library_likes_and_filters(tmp_path):
    books = tmp_path / "books"
    books.mkdir()
    (books / "Autor - Partilhado.epub").write_bytes(b"x")
    c = app(tmp_path, books)
    me = c.get("/api/profiles").json()[0]["id"]
    assert c.post("/api/profiles", json={"name": "", "avatar": "gato"}).json()["fields"].keys() == {"profileName", "profileAvatar"}
    joana = c.post("/api/profiles", json={"name": "Joana", "avatar": "owl"}).json()
    J, R = {"X-Profile": joana["id"]}, {"X-Profile": me}
    assert c.get("/api/library", headers=J).json() == []
    assert len(c.get("/api/library", headers=R).json()) == 1
    c.post("/api/settings", json={"searchFilters": {"language": "portuguese"}}, headers=J)
    assert c.get("/api/settings", headers=R).json()["searchFilters"]["language"] == "english"
    assert c.get("/api/library", headers={"X-Profile": "naoexiste"}).json()["profile"] is True
    assert c.post(f"/api/profiles/{joana['id']}", json={"name": "Jo", "avatar": "cat"}).json()["name"] == "Jo"

    # Apagar num perfil só tira da sua biblioteca enquanto outro perfil tiver o livro.
    c.app.state.profiles.tastes(joana["id"]).add_file("Autor - Partilhado.epub")
    assert c.post("/api/library/delete", json={"file": "Autor - Partilhado.epub"}, headers=R).json()["trashed"] is None
    assert (books / "Autor - Partilhado.epub").exists()
    assert c.post("/api/library/delete", json={"file": "Autor - Partilhado.epub"}, headers=R).status_code == 404
    assert c.post("/api/library/delete", json={"file": "Autor - Partilhado.epub"}, headers=J).json()["trashed"] == "Autor - Partilhado.epub"

    assert c.post(f"/api/profiles/{joana['id']}/delete", json={}).json() == {"ok": True}
    assert c.post(f"/api/profiles/{me}/delete", json={}).status_code == 409  # fica sempre um


def test_download_reuses_file_of_other_profile(tmp_path):
    """Um livro que outro perfil já descarregou não gasta download: o ficheiro passa a estar nos dois."""
    class Z:
        calls = 0

        def download_link(self, *a):
            Z.calls += 1
            return {"downloadLink": "u", "extension": "epub"}

        def download(self, url, dest, progress):
            dest.write_bytes(b"epub")

    added = {"a": [], "b": []}
    d = Downloads(Z(), guard=lambda: "utun5", folder=tmp_path)
    book = {"id": 1, "hash": "ab", "title": "Livro", "author": "Autor", "extension": "epub"}
    for who in ("a", "b"):
        job = d.start(book, on_done=added[who].append)
        while d.get(job)["status"] not in ("done", "error"):
            threading.Event().wait(0.01)
    assert Z.calls == 1 and d.get(job)["reused"] is True
    assert added == {"a": ["Autor - Livro.epub"], "b": ["Autor - Livro.epub"]}


def test_legacy_zlib_web_data_moves_to_booklix(tmp_path, monkeypatch):
    import keyring
    from booklix import legacy

    vault = {}
    monkeypatch.setattr(keyring, "get_password", lambda s, n: vault.get((s, n)))
    monkeypatch.setattr(keyring, "set_password", lambda s, n, v: vault.__setitem__((s, n), v))
    monkeypatch.setattr(keyring, "delete_password", lambda s, n: vault.pop((s, n)))
    vault[("zlib-web", "remix_userkey")] = "k"
    old, new, taken = tmp_path / "old", tmp_path / "new", tmp_path / "taken"
    (old / "profiles").mkdir(parents=True)
    taken.mkdir()
    legacy.migrate([(old, new), (tmp_path / "nada", tmp_path / "x"), (new, taken)])
    assert (new / "profiles").is_dir() and not old.exists() and new.exists()  # não vai por cima de "taken"
    assert vault == {("booklix", "remix_userkey"): "k"}
