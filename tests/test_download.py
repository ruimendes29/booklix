import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zlib_web import downloads as dl
from zlib_web import epub, vpn
from zlib_web.downloads import Downloads, safe_name, unique
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def make_epub(path: Path, lang: str | None = "en-US") -> Path:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>')
        meta = f"<dc:language>{lang}</dc:language>" if lang else ""
        z.writestr("OEBPS/content.opf", f'<package><metadata xmlns:dc="x"><dc:title>T</dc:title>{meta}</metadata></package>')
    return path


def test_safe_name_and_unique(tmp_path):
    assert safe_name("A/B", 'C: "D"?', "epub") == "A B - C D.epub"
    assert safe_name("", "../../etc/passwd", "epub") == "etc passwd.epub"
    assert len(safe_name("x", "y" * 400, "epub")) <= 160
    (tmp_path / "a.epub").write_text("x")
    assert unique(tmp_path / "a.epub").name == "a (2).epub"


def test_epub_language(tmp_path):
    assert epub.language(make_epub(tmp_path / "a.epub", "en-US")) == "en"
    assert epub.language(make_epub(tmp_path / "b.epub", None)) is None
    (tmp_path / "c.epub").write_text("não é zip")
    assert epub.language(tmp_path / "c.epub") is None


class FakeZLib:
    def __init__(self, lang="en", chunks=1):
        self.lang, self.chunks, self.links = lang, chunks, 0

    def download_link(self, book_id, book_hash):
        self.links += 1
        return {"downloadLink": "https://x/f", "extension": "epub"}

    def download(self, url, dest, on_progress):
        tmp = dest.with_suffix(".epub.part")
        tmp.write_text("a")
        try:
            for i in range(self.chunks):
                on_progress(i + 1, self.chunks)
        except BaseException:
            tmp.unlink()
            raise
        tmp.unlink()
        return make_epub(dest, self.lang)


BOOK = {"id": 1, "hash": "abc", "title": "Ensaio sobre a cegueira", "author": "José Saramago", "language": "Portuguese", "extension": "epub"}


def wait(d, job_id):
    for _ in range(200):
        if d.get(job_id)["status"] in ("done", "error"):
            return d.get(job_id)
        time.sleep(0.01)
    raise AssertionError("download não acabou")


def test_download_detects_language_mismatch(tmp_path):
    d = Downloads(FakeZLib(lang="en"), guard=lambda: "utun5", folder=tmp_path)
    job = wait(d, d.start(BOOK))
    assert job["status"] == "done" and job["file"] == "José Saramago - Ensaio sobre a cegueira.epub"
    assert job["epubLanguage"] == {"code": "EN", "name": "Inglês"} and job["languageMatches"] is False


def test_same_book_twice_uses_one_download(tmp_path):
    z = FakeZLib(lang="pt", chunks=50)
    d = Downloads(z, guard=lambda: "utun5", folder=tmp_path)
    a, b = d.start(BOOK), d.start(BOOK)
    assert a == b
    assert wait(d, a)["languageMatches"] is True and z.links == 1


def test_vpn_drop_cancels_and_removes_partial(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "VPN_RECHECK", -1)

    def guard():
        raise vpn.VpnError("O tráfego sai pela en0 sem VPN. Liga a VPN.")

    d = Downloads(FakeZLib(chunks=3), guard=guard, folder=tmp_path)
    job = wait(d, d.start(BOOK))
    assert job["status"] == "error" and job["error"].startswith("Download cancelado")
    assert list(tmp_path.iterdir()) == []


class FakeApiZLib:
    logged_in = False

    def book(self, book_id, book_hash):
        return {**BOOK, "id": book_id, "hash": book_hash, "extension": "pdf", "description": "<p>Sinopse</p>",
                "categories": {"1": "Fiction - Literary"}}

    def formats(self, book_id, book_hash):
        return [{"id": 2, "hash": "def", "title": "E", "extension": "epub", "language": "Portuguese"},
                {"id": 3, "hash": "fed", "title": "E", "extension": "mobi"}]


def test_book_endpoint_and_download_needs_login(tmp_path):
    c = TestClient(create_app(lambda: "utun5", zlib=FakeApiZLib(), store=MemoryStore(), download_folder=tmp_path),
                   base_url="http://localhost")
    assert c.get("/api/book/1/..%2Fx").status_code in (400, 404)
    assert c.get("/api/book/0/abc").json()["fields"] == {"bookId": "Entre 1 e 9999999999."}
    b = c.get("/api/book/1/abc").json()
    assert b["synopsis"] == "Sinopse" and b["categories"] == ["Literary"]
    assert [e["id"] for e in b["editions"]] == [2, 3]  # todos os outros formatos
    assert c.post("/api/download", json={"id": 1, "hash": "abc"}).status_code == 401
    assert c.get("/api/download/nada").status_code == 404


def test_other_editions_keep_only_the_same_book():
    from zlib_web.server import other_editions, short_title

    class Z:
        def search(self, q, limit, extensions):
            self.q, self.ext = q, extensions
            return {"books": [{"id": 1, "title": "Atomic Habits: An Easy Way", "author": "James Clear"},
                              {"id": 2, "title": "Atomic Habits", "author": "Clear, James"},
                              {"id": 3, "title": "Workbook for James Clear's Atomic Habits", "author": "Companion"},
                              {"id": 4, "title": "Feel-Good Productivity", "author": "James Clear"}]}

    z = Z()
    assert short_title("Atomic Habits: Tiny Changes (Book 1)") == "atomic habits"
    eds = other_editions(z, {"title": "Atomic Habits: Tiny Changes", "author": "James Clear"})
    assert z.q == "atomic habits clear james" and z.ext == ()
    assert [e["id"] for e in eds] == [1, 2]
