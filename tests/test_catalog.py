import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from booklix import langs
from booklix.catalog import Catalog, plain, top_category
from booklix.server import create_app
from booklix.session import MemoryStore

FIX = Path(__file__).parent / "fixtures"
POPULAR = json.loads((FIX / "most_popular.json").read_text(encoding="utf-8"))[:12]
DETAIL = json.loads((FIX / "book.json").read_text(encoding="utf-8"))


class FakeZLib:
    logged_in = False

    def __init__(self):
        self.calls = 0
        self.http = httpx.Client(transport=httpx.MockTransport(
            lambda r: httpx.Response(200, content=b"\xff\xd8jpg", headers={"content-type": "image/jpeg"})))

    def most_popular(self):
        self.calls += 1
        return POPULAR

    def book(self, book_id, book_hash):
        if book_id == POPULAR[1]["id"]:
            raise RuntimeError("falhou")
        cat = {"1": "Romance - Contemporary"} if book_id % 2 else {"2": "Science (General) - Physics"}
        return {**DETAIL, "id": book_id, "hash": book_hash, "title": f"Livro {book_id}", "categories": cat, "language": "Portuguese"}


def test_langs():
    assert langs.code("English") == "en"
    assert langs.label("Portuguese") == {"code": "PT", "name": "Português"}
    assert langs.label("Klingon") == {"code": "KLI", "name": "Klingon"}
    assert langs.label(None) is None


def test_plain_and_category():
    assert plain("<b>Olá</b> &amp; <i>adeus</i>") == "Olá & adeus"
    assert plain("palavra " * 100, limit=20).endswith("…")
    assert top_category({"555": "Romance - Contemporary Romance"}) == "Romance"
    assert top_category([]) is None


def test_home_rows_featured_and_cache():
    z = FakeZLib()
    cat = Catalog(z)
    home = cat.home()
    titles = [r["title"] for r in home["rows"]]
    assert titles[0] == "Mais populares"
    assert len(home["rows"][0]["books"]) == 11  # o livro que falhou fica de fora
    assert {"Romance", "Science (General)"} <= set(titles)
    b = home["rows"][0]["books"][0]
    assert b["language"] == {"code": "PT", "name": "Português"}
    assert b["cover"].startswith("/api/cover?u=https%3A%2F%2F")
    assert "<" not in home["featured"]["synopsis"]
    cat.home()
    assert z.calls == 1  # segunda chamada vem da cache


def test_cover_proxy_only_cdn(tmp_path):
    c = TestClient(create_app(lambda: "utun5", zlib=FakeZLib(), cover_cache=tmp_path, store=MemoryStore()), base_url="http://localhost")
    assert c.get("/api/cover", params={"u": "http://169.254.169.254/x"}).status_code == 400
    assert c.get("/api/cover", params={"u": "https://evil.com/a.cdn-zlib.sk"}).status_code == 400
    r = c.get("/api/cover", params={"u": "https://s3proxy-alp2-covers.cdn-zlib.sk/a.jpg"})
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert len(list(tmp_path.iterdir())) == 2  # imagem + tipo em cache


def test_language_variants():
    assert langs.label("Brazilian Portuguese") == {"code": "BR", "name": "Português (Brasil)"}
    assert langs.code("Brazilian Portuguese") == "pt"  # compara bem com dc:language = pt
    assert langs.label("Brazilian") == {"code": "BR", "name": "Português (Brasil)"}
    assert langs.label("Croatian") == {"code": "HR", "name": "Croata"}


def test_group_cards_merges_editions_and_prefers_language():
    from booklix.catalog import group_cards
    cards = [
        {"id": 1, "title": "Atomic Habits: Tiny Changes", "author": "Clear, James", "language": {"code": "DE"}, "extension": "epub"},
        {"id": 2, "title": "Atomic Habits", "author": "James Clear", "language": {"code": "EN"}, "extension": "pdf"},
        {"id": 3, "title": "Atomic Habits (Edition 2)", "author": "James Clear", "language": {"code": "EN"}, "extension": "epub"},
        {"id": 4, "title": "Atomic Habits Workbook", "author": "Companion", "language": {"code": "EN"}, "extension": "epub"},
    ]
    out = group_cards(cards, "en")
    assert [(c["id"], c["editions"]) for c in out] == [(3, 3), (4, 1)]  # inglês + EPUB à frente; workbook é outro livro
    assert group_cards(cards)[0]["id"] == 1  # sem língua preferida: o primeiro EPUB
