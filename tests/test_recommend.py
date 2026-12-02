import json
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from zlib_web import library, recommend
from zlib_web.catalog import Catalog
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def gemini(answer, seen=None, status=200):
    def handler(r):
        if seen is not None:
            seen["key"] = r.headers.get("x-goog-api-key")
            seen["body"] = json.loads(r.content)
        return httpx.Response(status, json={"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]}}]})
    return recommend.client(lambda: "utun5", transport=httpx.MockTransport(handler))


ANSWER = {"featured": {"title": "Emma", "author": "Jane Austen", "reason": "Porque gostaste de Orgulho e Preconceito"},
          "recommendations": [{"title": "Emma", "author": "Jane Austen", "reason": "Mesma autora"},
                              {"title": "Livro Inventado", "author": "Ninguém", "reason": "x"},
                              {"title": "Pride and Prejudice", "author": "Jane Austen", "reason": "já tem"}]}


def test_recommend_sends_tastes_and_schema():
    seen = {}
    out = recommend.recommend(gemini(ANSWER, seen), "CHAVE", [{"title": "Pride and Prejudice", "author": "Jane Austen"}],
                              [{"title": "Emma", "author": "Jane Austen"}])
    assert seen["key"] == "CHAVE"
    text = seen["body"]["contents"][0]["parts"][0]["text"]
    assert "Pride and Prejudice" in text and "Emma" in text and "português de Portugal" in text
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert out["featured"]["title"] == "Emma" and len(out["recommendations"]) == 3


def test_bad_key_is_explained():
    with pytest.raises(recommend.GeminiError, match="chave"):
        recommend.recommend(gemini({}, status=403), "X", [], [])


class Z:
    logged_in = True

    def __init__(self):
        self.queries = []

    def most_popular(self):
        return [{"id": 1, "hash": "a"}, {"id": 2, "hash": "b"}]

    def book(self, i, h):
        title = {1: "Emma", 2: "Pride and Prejudice"}[i]
        return {"id": i, "hash": h, "title": title, "author": "Jane Austen", "language": "English", "extension": "epub",
                "description": "<p>Sinopse</p>", "cover": "https://x.cdn-zlib.sk/c.jpg", "categories": {"1": "Fiction - Classics"}}

    def search(self, q, **kw):
        self.queries.append((q, kw))
        if kw.get("order") == "popular":  # filas por género
            cat = {"fantasy": "Science Fiction - Fantasy"}.get(q, "Other - Nada")
            return {"books": [{"id": 100 + n, "hash": "c", "title": f"Livro {n}", "author": "A", "language": "English" if n % 2 else "Chinese",
                               "extension": "epub", "categories": {"9": cat}} for n in range(10)]}
        return {"books": []}


def test_home_with_recommendations_and_genre_rows():
    downloaded = [{"file": "Jane Austen - Pride and Prejudice.epub", "title": "Pride and Prejudice", "author": "Jane Austen",
                   "language": {"code": "EN", "name": "Inglês"}}]
    cat = Catalog(Z(), library=lambda: downloaded, recommender=lambda d, p: recommend.recommend(gemini(ANSWER), "K", d, p))
    home = cat.home()
    titles = [r["title"] for r in home["rows"]]
    assert titles[0] == "Recomendados para ti" and titles[1] == "Mais populares" and "Fantasia" in titles
    rec = home["rows"][0]["books"]
    assert [b["title"] for b in rec] == ["Emma"]  # inventado não existe; o que já tem fica de fora
    assert rec[0]["reason"] == "Mesma autora"
    assert home["featured"]["title"] == "Emma" and home["featured"]["reason"].startswith("Porque") and home["featured"]["synopsis"] == "Sinopse"
    fantasy = next(r for r in home["rows"] if r["title"] == "Fantasia")
    assert len(fantasy["books"]) == 5  # só inglês (a língua dos descarregados), nada de chinês


def test_home_survives_gemini_failure():
    def broken(d, p):
        raise recommend.GeminiError("x")

    home = Catalog(Z(), library=lambda: [], recommender=broken).home()
    assert home["rows"][0]["title"] == "Mais populares" and home["featured"]["title"] == "Emma"


def make_epub(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", '<rootfile full-path="OEBPS/c.opf"/>')
        z.writestr("OEBPS/c.opf", '<metadata><meta name="cover" content="img1"/></metadata><manifest><item id="img1" href="images/capa.jpg" media-type="image/jpeg"/></manifest>')
        z.writestr("OEBPS/images/capa.jpg", b"\xff\xd8JPEG")
    return path


def test_library_cover_delete_and_gemini_key(tmp_path):
    books, trash = tmp_path / "books", tmp_path / "Lixo"
    books.mkdir()
    make_epub(books / "Autor - Livro.epub")
    store = MemoryStore()
    c = TestClient(create_app(lambda: "utun5", store=store, download_folder=books, trash_dir=trash), base_url="http://localhost")
    entry = c.get("/api/library").json()[0]
    r = c.get(entry["cover"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content == b"\xff\xd8JPEG"
    assert c.get("/api/library/cover", params={"file": "../x.epub"}).status_code == 404
    assert c.post("/api/library/delete", json={"file": "../../etc/passwd"}).status_code == 404
    assert c.post("/api/library/delete", json={"file": "Autor - Livro.epub"}).json() == {"ok": True, "trashed": "Autor - Livro.epub"}
    assert (trash / "Autor - Livro.epub").exists() and c.get("/api/library").json() == []
    assert c.get("/api/gemini").json() == {"configured": False}
    assert c.post("/api/gemini", json={"geminiKey": "curta"}).status_code == 400
    assert c.post("/api/gemini", json={"geminiKey": "test-gemini-key-00000000000000"}).json() == {"configured": True}
    assert store.gemini == "test-gemini-key-00000000000000"
    assert c.post("/api/gemini/clear", json={}).json() == {"configured": False} and store.gemini is None


def test_trash_never_overwrites(tmp_path):
    (tmp_path / "Lixo").mkdir()
    (tmp_path / "Lixo" / "a.epub").write_text("velho")
    (tmp_path / "a.epub").write_text("novo")
    assert library.trash(tmp_path / "a.epub", tmp_path / "Lixo") == "a (2).epub"
