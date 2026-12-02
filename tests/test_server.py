from fastapi.testclient import TestClient

from zlib_web import vpn
from zlib_web.server import create_app
from zlib_web.session import MemoryStore


def no_vpn():
    raise vpn.VpnError("O tráfego sai pela en0 sem VPN. Liga a VPN.")


def client(guard):
    app = create_app(guard, store=MemoryStore())

    @app.get("/api/ping")  # rota de teste atrás da guarda
    def ping():
        return {"pong": True}

    @app.post("/api/act")
    def act():
        return {"done": True}

    return TestClient(app, base_url="http://localhost")


def test_vpn_status_reports_both_states():
    assert client(lambda: "utun5").get("/api/vpn").json() == {"ok": True, "interface": "utun5", "error": None}
    r = client(no_vpn).get("/api/vpn").json()
    assert r["ok"] is False and "en0" in r["error"]


def test_api_blocked_without_vpn():
    r = client(no_vpn).get("/api/ping")
    assert r.status_code == 503 and r.json()["vpn"] is False


def test_api_allowed_with_vpn():
    assert client(lambda: "utun5").get("/api/ping").json() == {"pong": True}


def test_foreign_host_rejected():
    c = client(lambda: "utun5")
    assert c.get("/api/ping", headers={"host": "evil.example"}).status_code == 400


def test_post_requires_json():
    c = client(lambda: "utun5")
    assert c.post("/api/act", data={"a": "1"}).status_code == 415
    assert c.post("/api/act", json={"a": 1}).json() == {"done": True}
