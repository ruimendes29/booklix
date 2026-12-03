import json

import httpx
import pytest

from booklix import vpn
from booklix.api import ZLib, ZLibError

ROUTE_EN0 = "   route to: default\ndestination: default\n    gateway: 192.168.178.1\n  interface: en0\n"
ROUTE_UTUN = "   route to: default\ndestination: default\n  interface: utun5\n"
ROUTE_NONE = "route: writing to routing socket: not in table\n"


def test_vpn_accepts_tunnel_without_ipv6():
    vpn.check(ROUTE_UTUN, ROUTE_NONE)


def test_vpn_rejects_wifi():
    with pytest.raises(vpn.VpnError, match="en0"):
        vpn.check(ROUTE_EN0, ROUTE_NONE)


def test_vpn_rejects_ipv6_leak():
    with pytest.raises(vpn.VpnError, match="IPv6"):
        vpn.check(ROUTE_UTUN, ROUTE_EN0)


def test_vpn_rejects_no_route():
    with pytest.raises(vpn.VpnError):
        vpn.check(ROUTE_NONE, ROUTE_NONE)


def mock(handler):
    return httpx.MockTransport(handler)


def test_guard_blocks_before_any_request():
    sent = []

    def guard():
        raise vpn.VpnError("sem vpn")

    z = ZLib(guard=guard, transport=mock(lambda r: sent.append(r) or httpx.Response(200, json={"success": 1})))
    with pytest.raises(vpn.VpnError):
        z.most_popular()
    assert sent == []


def test_login_sets_tokens_and_search_sends_filters():
    seen = {}

    def handler(r: httpx.Request):
        if r.url.path == "/eapi/user/login":
            return httpx.Response(200, json={"success": 1, "user": {"id": 42, "remix_userkey": "k"}})
        seen["cookie"] = r.headers.get("cookie", "")
        seen["body"] = r.content.decode()
        return httpx.Response(200, json={"success": 1, "books": [{"id": 1, "language": "english"}]})

    z = ZLib(guard=lambda: None, transport=mock(handler))
    z.login("a@b.c", "x")
    assert z.search("austen", languages=["portuguese"])["books"][0]["language"] == "english"
    assert "remix_userid=42" in seen["cookie"] and "remix_userkey=k" in seen["cookie"]
    assert "extensions%5B%5D=epub" in seen["body"] and "languages%5B%5D=portuguese" in seen["body"]


def test_api_error_and_html_raise():
    z = ZLib(guard=lambda: None, transport=mock(lambda r: httpx.Response(200, json={"success": 0, "error": "Daily limit"})))
    with pytest.raises(ZLibError, match="Daily limit"):
        z.recently()
    z = ZLib(guard=lambda: None, transport=mock(lambda r: httpx.Response(200, text="<html>")))
    with pytest.raises(ZLibError, match="não é JSON"):
        z.recently()


def test_download_writes_only_complete_file(tmp_path):
    z = ZLib(guard=lambda: None, transport=mock(lambda r: httpx.Response(200, content=b"PK" * 100)))
    dest = z.download("https://x/f.epub", tmp_path / "b.epub")
    assert dest.read_bytes() == b"PK" * 100
    assert not (tmp_path / "b.epub.part").exists()


def test_login_with_server_cookies_does_not_conflict():
    # A Z-Library devolve Set-Cookie com domínio; antes isto duplicava os cookies e dava CookieConflict.
    def handler(r: httpx.Request):
        if r.url.path == "/eapi/user/login":
            return httpx.Response(200, json={"success": 1, "user": {"id": 42, "remix_userkey": "k"}}, headers=[
                ("set-cookie", "remix_userid=42; Domain=z-lib.gd; Path=/"),
                ("set-cookie", "remix_userkey=k; Domain=z-lib.gd; Path=/"),
            ])
        return httpx.Response(200, json={"success": 1, "user": {"downloads_today": 0}}, headers=[
            ("set-cookie", "remix_userkey=k; Domain=.z-lib.gd; Path=/")])

    z = ZLib("z-lib.gd", guard=lambda: None, transport=mock(handler))
    z.login("a@b.c", "x")
    z.set_tokens("42", "k")
    assert z.logged_in
    z.profile()
    assert z.logged_in
    z.clear_tokens()
    assert not z.logged_in


def test_windows_tunnel_by_adapter():
    wifi = "Realtek 8851BE Wireless LAN WiFi 6 PCI-E NIC"
    assert vpn.check_windows("Surfshark WireGuard", None) == "Surfshark WireGuard"
    assert vpn.check_windows("OpenVPN Data Channel Offload", "Wintun Userspace Tunnel")
    for v4, v6 in ((wifi, None), ("Surfshark WireGuard", wifi), (None, None)):
        with pytest.raises(vpn.VpnError):
            vpn.check_windows(v4, v6)
