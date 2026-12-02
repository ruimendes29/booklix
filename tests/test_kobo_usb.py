from fastapi.testclient import TestClient

from zlib_web import kobo_usb
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def volumes(tmp_path, kobo=True):
    vols = tmp_path / "Volumes"
    (vols / "Macintosh HD").mkdir(parents=True)
    if kobo:
        (vols / "KOBOeReader" / ".kobo").mkdir(parents=True)
    return vols


def test_detect(tmp_path):
    assert kobo_usb.detect(volumes(tmp_path)).name == "KOBOeReader"
    assert kobo_usb.detect(volumes(tmp_path / "b", kobo=False)) is None
    assert kobo_usb.detect(tmp_path / "nao-existe") is None


def test_copy_plain_epub_without_kepubify(tmp_path, monkeypatch):
    monkeypatch.setattr(kobo_usb, "kepubify_path", lambda: None)
    vol = volumes(tmp_path) / "KOBOeReader"
    src = tmp_path / "Autor - Livro.epub"
    src.write_bytes(b"epub")
    assert kobo_usb.copy(src, vol) == {"file": "Autor - Livro.epub", "kepub": False}
    assert kobo_usb.copy(src, vol) == {"file": "Autor - Livro (2).epub", "kepub": False}  # não escreve por cima
    assert sorted(p.name for p in vol.iterdir() if not p.name.startswith(".kobo")) == ["Autor - Livro (2).epub", "Autor - Livro.epub"]


def test_copy_uses_kepub_when_available(tmp_path, monkeypatch):
    def fake(src, out_dir):
        out = out_dir / "Autor - Livro.kepub.epub"
        out.write_bytes(b"kepub")
        return out

    monkeypatch.setattr(kobo_usb, "_to_kepub", fake)
    vol = volumes(tmp_path) / "KOBOeReader"
    src = tmp_path / "Autor - Livro.epub"
    src.write_bytes(b"epub")
    assert kobo_usb.copy(src, vol) == {"file": "Autor - Livro.kepub.epub", "kepub": True}
    assert (vol / "Autor - Livro.kepub.epub").read_bytes() == b"kepub"


def test_usb_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(kobo_usb, "kepubify_path", lambda: None)
    vols = volumes(tmp_path)
    book = tmp_path / "Livro.epub"
    book.write_bytes(b"epub")
    app = create_app(lambda: "utun5", store=MemoryStore(), download_folder=tmp_path, volumes=vols)
    c = TestClient(app, base_url="http://localhost")
    assert c.get("/api/kobo/usb").json() == {"connected": True, "name": "KOBOeReader", "kepubify": False}
    assert c.post("/api/kobo/usb", json={"jobId": "nada"}).status_code == 404
    app.state.downloads.jobs["j"] = {"status": "done", "path": str(book)}
    assert c.post("/api/kobo/usb", json={"jobId": "j"}).json() == {"file": "Livro.epub", "kepub": False}
