from fastapi.testclient import TestClient

from booklix import vpn
from booklix.server import create_app
from booklix.session import MemoryStore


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


def test_zlib_unreachable_is_a_message_not_500():
    import httpx
    from booklix.api import ZLib

    def refuse(request):
        raise httpx.ConnectError("EOF occurred in violation of protocol", request=request)

    zlib = ZLib("z-lib.gd", guard=lambda: None, transport=httpx.MockTransport(refuse))
    store = MemoryStore()
    store.set("1", "key")
    c = TestClient(create_app(lambda: "utun5", zlib=zlib, store=store), base_url="http://localhost")
    r = c.post("/api/login", json={"email": "a@b.pt", "password": "x"})
    assert r.status_code == 502 and "z-lib.gd" in r.json()["error"]
    assert store.get() == ("1", "key")  # falha de rede não apaga a sessão
