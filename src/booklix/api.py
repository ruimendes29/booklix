"""Cliente da API da app Android da Z-Library (/eapi).

Confirmado a 2026-12-02 em z-lib.gd, sem login: info/languages, info/extensions, book/most-popular,
book/{id}/{hash} e book/{id}/{hash}/formats. Com login (spike do Rui) funcionam também
book/search (traz language e extension em cada livro), user/profile e book/{id}/{hash}/file.
book/recently vem sem "books" mesmo com login. z-library.sk responde com
uma página anti-bot (HTTP 513), por isso não serve.
A 2026-12-03 z-lib.gd e z-library.sk deixaram de aceitar ligações TLS (timeout / EOF), com ou sem
mudar de servidor na VPN; z-library.ec responde à mesma eapi (languages, most-popular).
Cada pedido passa primeiro pela guarda de VPN (hook do httpx), incluindo redirects.
"""
import os
from collections.abc import Callable
from pathlib import Path

import httpx

from . import vpn

DEFAULT_DOMAIN = os.environ.get("ZLIB_DOMAIN", "z-library.ec")  # o domínio muda de vez em quando


class ZLibError(RuntimeError):
    pass


class ZLib:
    def __init__(self, domain: str = DEFAULT_DOMAIN, *, guard: Callable[[], None] = vpn.require,
                 transport: httpx.BaseTransport | None = None):
        self.guard = guard
        self.http = httpx.Client(
            base_url=f"https://{domain}",
            follow_redirects=True,
            timeout=30,
            cookies={"siteLanguage": "en"},
            event_hooks={"request": [lambda _req: self.guard()]},
            transport=transport,
        )

    # --- sessão ---

    def login(self, email: str, password: str) -> dict:
        user = self._json("POST", "/eapi/user/login", data={"email": email, "password": password})["user"]
        self.set_tokens(str(user["id"]), user["remix_userkey"])
        return user

    def set_tokens(self, user_id: str, user_key: str) -> None:
        # A Z-Library também manda estes cookies com domínio; sem limpar primeiro ficavam duplicados (CookieConflict).
        self.clear_tokens()
        self.http.cookies.set("remix_userid", user_id)
        self.http.cookies.set("remix_userkey", user_key)

    def clear_tokens(self) -> None:
        jar = self.http.cookies.jar
        for c in [c for c in jar if c.name in ("remix_userid", "remix_userkey")]:
            jar.clear(c.domain, c.path, c.name)

    @property
    def logged_in(self) -> bool:
        return any(c.name == "remix_userkey" for c in self.http.cookies.jar)

    def languages(self) -> dict:
        """{'english': 'English', ...}; não precisa de login."""
        return self._json("GET", "/eapi/info/languages")["languages"]

    def profile(self) -> dict:
        return self._json("GET", "/eapi/user/profile")["user"]

    # --- livros ---

    def search(self, query: str, *, extensions=("epub",), languages=(), page: int = 1, limit: int = 20,
               order: str | None = None, year_from: int | None = None, year_to: int | None = None) -> dict:
        """Devolve {'books': [...], 'pagination': {...}} tal como a API."""
        data = {"message": query, "page": page, "limit": limit,
                "extensions[]": list(extensions), "languages[]": list(languages)}
        for k, v in (("order", order), ("yearFrom", year_from), ("yearTo", year_to)):
            if v:
                data[k] = v
        body = self._json("POST", "/eapi/book/search", data=data)
        return {"books": body.get("books", []), "pagination": body.get("pagination", {})}

    def most_popular(self) -> list[dict]:
        """Só id, hash, title, author, cover, isbn: sem língua nem formato (vêm de book())."""
        return self._json("GET", "/eapi/book/most-popular")["books"]

    def recently(self) -> list[dict]:
        # Mesmo com login vem só {"success": 1}, sem "books".
        return self._json("GET", "/eapi/book/recently").get("books", [])

    def book(self, book_id, book_hash) -> dict:
        return self._json("GET", f"/eapi/book/{book_id}/{book_hash}")["book"]

    def formats(self, book_id, book_hash) -> list[dict]:
        """Outras edições/formatos do mesmo livro."""
        return self._json("GET", f"/eapi/book/{book_id}/{book_hash}/formats")["books"]

    def download_link(self, book_id, book_hash) -> dict:
        """Devolve {'downloadLink', 'extension', ...}; gasta 1 download do limite diário."""
        return self._json("GET", f"/eapi/book/{book_id}/{book_hash}/file")["file"]

    def download(self, url: str, dest: Path, on_progress: Callable[[int, int], None] | None = None) -> Path:
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            with self.http.stream("GET", url) as r:
                r.raise_for_status()
                total = int(r.headers.get("content-length", 0))
                done = 0
                with tmp.open("wb") as f:
                    for chunk in r.iter_bytes():
                        f.write(chunk)
                        done += len(chunk)
                        if on_progress:
                            on_progress(done, total)
        except BaseException:
            tmp.unlink(missing_ok=True)  # não deixar ficheiros a meio
            raise
        tmp.replace(dest)  # só aparece o .epub final quando está completo
        return dest

    # --- interno ---

    def _json(self, method: str, path: str, **kw) -> dict:
        r = self.http.request(method, path, **kw)
        r.raise_for_status()
        try:
            body = r.json()
        except ValueError:
            raise ZLibError(f"{path}: resposta não é JSON (HTTP {r.status_code}, {r.headers.get('content-type')})")
        if not body.get("success", 0):
            raise ZLibError(f"{path}: {body.get('error') or body}")
        return body
