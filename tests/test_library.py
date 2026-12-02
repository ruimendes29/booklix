import os
import zipfile

from fastapi.testclient import TestClient

from zlib_web import kobo_usb, library
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def epub_file(path, lang="pt"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", '<rootfile full-path="c.opf"/>')
        z.writestr("c.opf", f"<dc:language>{lang}</dc:language>")
    return path


def test_list_books_newest_first_with_language(tmp_path):
    old = epub_file(tmp_path / "José Saramago - Ensaio sobre a cegueira.epub")
    os.utime(old, (1, 1))
    (tmp_path / "Sem autor.pdf").write_bytes(b"pdf")
    (tmp_path / "meio.epub.part").write_bytes(b"x")
    (tmp_path / ".oculto.epub").write_bytes(b"x")
    books = library.list_books(tmp_path)
    assert [b["file"] for b in books] == ["Sem autor.pdf", "José Saramago - Ensaio sobre a cegueira.epub"]
    assert books[1]["author"] == "José Saramago" and books[1]["title"] == "Ensaio sobre a cegueira"
    assert books[1]["language"] == {"code": "PT", "name": "Português"}
    assert books[0]["author"] == "" and books[0]["language"] is None
    assert library.list_books(tmp_path / "nao-existe") == []


def test_resolve_never_leaves_the_folder(tmp_path):
    (tmp_path / "Livro.epub").write_bytes(b"x")
    outside = tmp_path.parent / "fora.epub"
    outside.write_bytes(b"x")
    assert library.resolve(tmp_path, "Livro.epub") == tmp_path / "Livro.epub"
    for bad in ["../fora.epub", "/etc/passwd", "sub/Livro.epub", ".oculto.epub", "", "nada.epub", "Livro.exe"]:
        assert library.resolve(tmp_path, bad) is None, bad


def test_send_library_file_by_usb(tmp_path, monkeypatch):
    monkeypatch.setattr(kobo_usb, "kepubify_path", lambda: None)
    books = tmp_path / "books"
    books.mkdir()
    epub_file(books / "Autor - Livro.epub")
    vols = tmp_path / "Volumes"
    (vols / "KOBOeReader" / ".kobo").mkdir(parents=True)
    c = TestClient(create_app(lambda: "utun5", store=MemoryStore(), download_folder=books, volumes=vols), base_url="http://localhost")
    assert c.get("/api/library").json()[0]["title"] == "Livro"
    assert c.post("/api/kobo/usb", json={"file": "../x.epub"}).status_code == 404
    assert c.post("/api/kobo/usb", json={"file": "Autor - Livro.epub"}).json() == {"file": "Autor - Livro.epub", "kepub": False}
