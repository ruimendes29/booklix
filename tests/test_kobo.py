import httpx
import pytest
from fastapi.testclient import TestClient

from zlib_web import kobo, vpn
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def fake_site(seen):
    def handler(r: httpx.Request):
        body = r.content.decode("latin-1")
        seen["url"], seen["body"] = str(r.url), body
        if 'name="key"\r\n\r\nAC2D' not in body:
            return httpx.Response(400, text="Unknown key ZZZZ")
        return httpx.Response(200, text="Uploaded livro.kepub.epub")
    return httpx.MockTransport(handler)


def test_send_posts_key_kepubify_and_file(tmp_path):
    seen = {}
    f = tmp_path / "livro.epub"
    f.write_bytes(b"PK-epub")
    http = kobo.client(lambda: "utun5", transport=fake_site(seen))
    assert kobo.send(http, f, "ac2d") == "Uploaded livro.kepub.epub"
    assert seen["url"] == "https://send.djazz.xyz/upload"
    assert 'name="kepubify"\r\n\r\non' in seen["body"] and 'filename="livro.epub"' in seen["body"] and "PK-epub" in seen["body"]


def test_unknown_key_is_explained(tmp_path):
    f = tmp_path / "livro.epub"
    f.write_bytes(b"x")
    with pytest.raises(kobo.KoboError, match="Código desconhecido"):
        kobo.send(kobo.client(lambda: "utun5", transport=fake_site({})), f, "ZZZZ")


def test_no_vpn_no_upload(tmp_path):
    seen = {}
    f = tmp_path / "livro.epub"
    f.write_bytes(b"x")

    def guard():
        raise vpn.VpnError("sem vpn")

    with pytest.raises(vpn.VpnError):
        kobo.send(kobo.client(guard, transport=fake_site(seen)), f, "AC2D")
    assert seen == {}


def test_endpoint_only_sends_finished_downloads(tmp_path):
    seen = {}
    f = tmp_path / "livro.epub"
    f.write_bytes(b"x")
    app = create_app(lambda: "utun5", store=MemoryStore(), download_folder=tmp_path,
                     kobo_http=kobo.client(lambda: "utun5", transport=fake_site(seen)))
    c = TestClient(app, base_url="http://localhost")
    assert c.post("/api/kobo", json={"jobId": "x", "key": "AC2D"}).status_code == 404
    assert c.post("/api/kobo", json={"jobId": "x", "key": "AB1"}).json()["fields"] == {"koboKey": "No mínimo 4 caracteres."}
    # Um job acabado, como o que o Downloads cria.
    app.state.downloads.jobs["j1"] = {"id": "j1", "status": "done", "path": str(f)}
    assert c.post("/api/kobo", json={"jobId": "j1", "key": "ac2d"}).json() == {"ok": True, "message": "Uploaded livro.kepub.epub"}
    r = c.post("/api/kobo", json={"jobId": "j1", "key": "ZZZZ"})
    assert r.status_code == 400 and r.json()["fields"]["koboKey"].startswith("Código desconhecido")
