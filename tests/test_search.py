import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from booklix import rules
from booklix.api import ZLibError
from booklix.server import create_app
from booklix.session import MemoryStore

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "shared" / "cases.json").read_text(encoding="utf-8"))
SEARCH = json.loads((ROOT / "tests" / "fixtures" / "search.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("key,value,message", CASES)
def test_shared_cases(key, value, message):
    assert rules.check(key, value)[1] == message


def test_rules_refuse_incomplete(tmp_path):
    f = tmp_path / "r.json"
    f.write_text('{"x": {"type": "text"}}')
    with pytest.raises(ValueError, match="maxLength"):
        rules.load(f)


class FakeZLib:
    def __init__(self):
        self.cookies, self.calls = {}, []

    logged_in = property(lambda self: "remix_userkey" in self.cookies)

    def set_tokens(self, uid, key):
        self.cookies = {"remix_userid": uid, "remix_userkey": key}

    def clear_tokens(self):
        self.cookies = {}

    def login(self, email, password):
        if password != "certa":
            raise ZLibError("/eapi/user/login: Incorrect email or password")
        return {"id": 7, "remix_userkey": "k"}

    def profile(self):
        return {"downloads_today": 1, "downloads_limit": 10}

    def search(self, query, **kw):
        self.calls.append((query, kw))
        return {"books": SEARCH[: kw["limit"]], "pagination": {}}


def make(store=None):
    z = FakeZLib()
    return z, TestClient(create_app(lambda: "utun5", zlib=z, store=store or MemoryStore()), base_url="http://localhost")


def test_search_needs_login_then_works():
    z, c = make()
    r = c.get("/api/search", params={"query": "austen"})
    assert r.status_code == 401 and r.json()["login"] is True
    assert c.post("/api/login", json={"email": "a@b.co", "password": "errada"}).status_code == 401
    r = c.post("/api/login", json={"email": "a@b.co", "password": "certa"})
    assert r.json() == {"loggedIn": True, "downloadsToday": 1, "downloadsLimit": 10}
    r = c.get("/api/search", params={"query": " austen ", "language": "portuguese", "extension": "epub", "yearFrom": "1990"})
    body = r.json()
    assert body["books"][0]["language"]["code"] == "EN" and body["hasMore"] is False
    q, kw = z.calls[-1]
    assert q == "austen" and kw["languages"] == ["portuguese"] and kw["extensions"] == ["epub"] and kw["year_from"] == 1990


def test_search_rejects_bad_input_with_all_messages():
    _, c = make(MemoryStore(("7", "k")))
    r = c.get("/api/search", params={"query": "", "extension": "exe", "page": "0"})
    assert r.status_code == 400
    assert r.json()["fields"] == {"query": "Obrigatório.", "extension": "Valor inválido.", "page": "Entre 1 e 100."}


def test_tokens_persist_and_logout_clears():
    store = MemoryStore(("7", "k"))
    _, c = make(store)
    assert c.get("/api/session").json()["loggedIn"] is True
    assert c.post("/api/logout", json={}).json() == {"loggedIn": False}
    assert store.tokens is None


def test_login_validates_email():
    _, c = make()
    r = c.post("/api/login", json={"email": "nada", "password": ""})
    assert r.json()["fields"] == {"email": "Email inválido.", "password": "Obrigatório."}


def test_same_author_ignores_order_accents_and_coauthors():
    from booklix.server import same_author
    assert same_author("José Saramago", "Saramago, Josè")
    assert same_author("José Saramago", "José Saramago, Pilar del Río")
    assert not same_author("José Saramago", "Ricardo Reis")
    assert not same_author("", "José Saramago")


def test_search_by_author_filters_results():
    z, c = make(MemoryStore(("7", "k")))
    books = [{"id": 1, "hash": "a", "title": "Ensaio", "author": "José Saramago"},
             {"id": 2, "hash": "b", "title": "Sobre Saramago", "author": "Outro Autor"}]
    z.search = lambda q, **kw: {"books": books, "pagination": {}}
    r = c.get("/api/search", params={"query": "José Saramago", "author": "José Saramago"}).json()
    assert [b["id"] for b in r["books"]] == [1]
    assert len(c.get("/api/search", params={"query": "José Saramago"}).json()["books"]) == 2
