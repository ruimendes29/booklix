import json
import sqlite3

import httpx
from fastapi.testclient import TestClient

from booklix import recommend, tastes
from booklix.server import create_app
from booklix.session import MemoryStore


def kobo_volume(tmp_path):
    vol = tmp_path / "Volumes" / "KOBOeReader"
    (vol / ".kobo").mkdir(parents=True)
    con = sqlite3.connect(vol / ".kobo" / "KoboReader.sqlite")
    con.execute("CREATE TABLE content (ContentID TEXT, ContentType INT, Title TEXT, Attribution TEXT, ReadStatus INT, ___PercentRead INT, Language TEXT, DateLastRead TEXT)")
    con.executemany("INSERT INTO content VALUES (?,?,?,?,?,?,?,?)", [
        ("a", 6, "Ensaio sobre a cegueira", "José Saramago", 2, 100, "pt", "2026-11-01"),
        ("a-1", 9, "Capítulo 1", None, 0, 0, None, None),               # capítulo, não é livro
        ("b", 6, "Atomic Habits", "James Clear", 1, 40, "en", "2026-11-20"),
        ("c", 6, "Atomic Habits", "James Clear", 0, 0, "en", None),     # duplicado
        ("d", 6, "", "Ninguém", 0, 0, None, None),
    ])
    con.commit()
    con.close()
    return vol


def test_read_kobo_only_books_in_last_read_order(tmp_path):
    vol = kobo_volume(tmp_path)
    before = (vol / ".kobo" / "KoboReader.sqlite").read_bytes()
    books = tastes.read_kobo(vol)
    assert [(b["title"], b["status"], b["percent"]) for b in books] == [
        ("Atomic Habits", "reading", 40), ("Ensaio sobre a cegueira", "finished", 100)]
    assert (vol / ".kobo" / "KoboReader.sqlite").read_bytes() == before  # nunca escreve no Kobo


def test_likes_persist_and_toggle(tmp_path):
    t = tastes.Tastes(tmp_path)
    t.set_like({"id": 1, "title": "A"}, True)
    t.set_like({"id": 2, "title": "B"}, True)
    assert tastes.Tastes(tmp_path).is_liked(1) and [b["title"] for b in t.likes()] == ["B", "A"]
    t.set_like({"id": 1}, False)
    assert not t.is_liked(1) and [b["title"] for b in t.likes()] == ["B"]


def test_prompt_uses_likes_and_kobo():
    text = recommend.prompt([], [], 5, liked=[{"title": "Emma", "author": "Jane Austen"}],
                            kobo=[{"title": "Atomic Habits", "author": "James Clear", "status": "finished"}])
    assert "Emma — Jane Austen" in text and "Atomic Habits — James Clear [lido]" in text and "já está no Kobo" in text


class Z:
    logged_in = True

    def book(self, i, h):
        return {"id": i, "hash": h, "title": "Emma", "author": "Jane Austen", "language": "English", "extension": "epub"}

    def search(self, q, **kw):  # só o Atomic Habits existe na Z-Library
        if "Atomic" not in q:
            return {"books": []}
        return {"books": [
            {"id": 8, "hash": "bad", "title": "Atomic Habits - Tome 2 (French Edition)", "author": "James Clear", "extension": "epub",
             "cover": "https://x.cdn-zlib.sk/f.jpg", "language": "French"},
            {"id": 7, "hash": "bad", "title": "原子习惯Atomic Habits", "author": "James Clear", "extension": "epub",
             "cover": "https://x.cdn-zlib.sk/c.jpg", "language": "Chinese"},
            {"id": 6, "hash": "bad", "title": "Tiny Changes: the follow-up to Atomic Habits", "author": "James Clear", "extension": "epub",
             "cover": "https://x.cdn-zlib.sk/t.jpg", "language": "English"},
            {"id": 9, "hash": "f00", "title": "Atomic Habits", "author": "James Clear", "extension": "epub",
             "cover": "https://x.cdn-zlib.sk/a.jpg", "language": "English"}]}


def test_like_and_kobo_sync_endpoints(tmp_path):
    vol = kobo_volume(tmp_path)
    c = TestClient(create_app(lambda: "utun5", zlib=Z(), store=MemoryStore(), tastes_dir=tmp_path / "cfg",
                              volumes=vol.parent), base_url="http://localhost")
    assert c.get("/api/likes/7").json() == {"liked": False}
    assert c.post("/api/likes", json={"id": 7, "hash": "../x", "liked": True}).status_code == 400
    assert c.post("/api/likes", json={"id": 7, "hash": "abc", "liked": True}).json() == {"liked": True}
    assert c.get("/api/likes").json()[0]["title"] == "Emma" and c.get("/api/likes/7").json() == {"liked": True}
    assert c.post("/api/likes", json={"id": 7, "hash": "abc", "liked": False}).json() == {"liked": False}
    assert c.get("/api/kobo/books").json() == {"syncedAt": None, "books": []}
    snap = c.post("/api/kobo/sync", json={}).json()
    assert len(snap["books"]) == 2 and snap["syncedAt"]
    atomic, ensaio = snap["books"]
    assert atomic["id"] == 9 and atomic["cover"].startswith("/api/cover?u=")
    assert "id" not in ensaio and ensaio["title"] == "Ensaio sobre a cegueira"  # não encontrado: só título
    assert json.loads(next((tmp_path / "cfg").glob("profiles/*/kobo_books.json")).read_text(encoding="utf-8"))["books"][0]["title"] == "Atomic Habits"


def test_sync_without_kobo(tmp_path):
    (tmp_path / "Volumes").mkdir()
    c = TestClient(create_app(lambda: "utun5", store=MemoryStore(), tastes_dir=tmp_path / "cfg", volumes=tmp_path / "Volumes"),
                   base_url="http://localhost")
    assert c.post("/api/kobo/sync", json={}).status_code == 409


def test_search_filters_saved_on_server_with_english_default(tmp_path):
    c = TestClient(create_app(lambda: "utun5", store=MemoryStore(), tastes_dir=tmp_path), base_url="http://localhost")
    assert c.get("/api/settings").json()["searchFilters"] == {"language": "english", "extension": "epub", "yearFrom": "", "yearTo": ""}
    bad = c.post("/api/settings", json={"searchFilters": {"extension": "exe"}})
    assert bad.status_code == 400 and "extension" in bad.json()["fields"]
    ok = c.post("/api/settings", json={"searchFilters": {"language": "portuguese", "extension": "", "yearFrom": "2000"}}).json()
    assert ok["searchFilters"] == {"language": "portuguese", "extension": "", "yearFrom": "2000", "yearTo": ""}
    # outro "dispositivo" (nova app sobre a mesma pasta) vê o mesmo
    other = TestClient(create_app(lambda: "utun5", store=MemoryStore(), tastes_dir=tmp_path), base_url="http://localhost")
    assert other.get("/api/settings").json()["searchFilters"]["language"] == "portuguese"
