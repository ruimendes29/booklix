"""Servidor local: só em 127.0.0.1, só aceita Host local, e nenhum /api/* corre sem VPN."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import html
import re
import unicodedata
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import httpx
import uvicorn
from fastapi.concurrency import run_in_threadpool
from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import kobo, kobo_usb, langs, legacy, library, recommend, rules, tastes, vpn
from .api import ZLib, ZLibError
from .catalog import Catalog, card, group_cards, group_key, plain, same_author, short_title, words
from .downloads import FOLDER, Downloads
from .profiles import Profiles
from .session import KeychainStore

HOST, PORT = "127.0.0.1", 8000
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
COVER_CACHE = Path.home() / ".cache" / "booklix" / "covers"
# Só se faz proxy para o CDN de capas da Z-Library (evita usar o servidor para pedir URLs arbitrários).
COVER_HOSTS = (".cdn-zlib.sk",)


SEARCH_LIMIT = 24


def other_editions(zlib, d: dict) -> list[dict]:
    """Outras edições do mesmo livro (mesmo título curto e mesmo autor, qualquer língua ou formato)."""
    short = short_title(d.get("title"))
    if not short:
        return []
    author = " ".join(sorted(w for w in words(d.get("author")) if len(w) >= 3))
    found = zlib.search(f"{short} {author}", limit=SEARCH_LIMIT, extensions=())["books"]
    key = group_key(d)
    return [b for b in found if group_key(b) == key][:12]


def create_app(guard=vpn.require, zlib: ZLib | None = None, cover_cache: Path = COVER_CACHE, store=None,
               download_folder: Path = FOLDER, kobo_http=None, volumes: Path | None = kobo_usb.VOLUMES,
               gemini_http=None, trash_dir: Path | None = library.TRASH, tastes_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Booklix", docs_url=None, redoc_url=None, openapi_url=None)
    zlib = zlib or ZLib(guard=guard)
    store = store or KeychainStore()
    gemini_http = gemini_http or recommend.client(guard)

    profiles = Profiles(tastes_dir or tastes.FOLDER, lambda: [b["file"] for b in library.list_books(download_folder)])
    app.state.profiles = profiles  # para os testes
    catalogs: dict[str, Catalog] = {}
    details: dict = {}  # detalhes dos livros da Z-Library, iguais para todos os perfis

    def catalog_for(pid: str) -> Catalog:
        """Página inicial e recomendações de cada perfil, a partir dos seus livros, gostos e Kobo."""
        if pid not in catalogs:
            my = profiles.tastes(pid)

            def recommender(downloaded, popular):
                key = store.get_gemini()
                if not key:
                    return None
                return recommend.recommend(gemini_http, key, downloaded, popular, liked=my.likes(), kobo=my.kobo()["books"])

            catalogs[pid] = Catalog(zlib, library=lambda: library.list_books(download_folder, my.library()),
                                    recommender=recommender, owned=lambda: [b["title"] for b in my.kobo()["books"]],
                                    prefer_lang=lambda: langs.code(my.filters()["language"]), details=details)
        return catalogs[pid]

    def mine(request: Request) -> tastes.Tastes:
        return profiles.tastes(request.state.profile)

    def catalog(request: Request) -> Catalog:
        return catalog_for(request.state.profile)

    if tokens := store.get():
        zlib.set_tokens(*tokens)
    languages_cache: dict = {}
    downloads = Downloads(zlib, guard=guard, folder=download_folder)
    app.state.downloads = downloads  # para os testes criarem jobs acabados
    kobo_http = kobo_http or kobo.client(guard)

    def invalid(errors: dict):
        return JSONResponse({"error": "Dados inválidos.", "fields": errors}, status_code=400)

    def need_login():
        return JSONResponse({"error": "Precisas de entrar na Z-Library.", "login": True}, status_code=401)

    @app.exception_handler(httpx.HTTPError)
    async def unreachable(request: Request, e: httpx.HTTPError):
        """Falhas de rede (domínio bloqueado, servidor em baixo) viram uma mensagem, não um 500; a sessão guardada fica."""
        try:
            host = e.request.url.host
        except RuntimeError:  # erro sem pedido associado
            host = "o servidor"
        return JSONResponse({"error": f"Não foi possível ligar a {host}. Tenta mais tarde ou muda de servidor na VPN."},
                            status_code=502)

    @app.middleware("http")
    async def vpn_and_json(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and path != "/api/vpn":
            # Ações só com JSON: força preflight CORS, que nunca é aceite, logo outros sites não as disparam.
            if request.method not in ("GET", "HEAD") and request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"error": "Content-Type tem de ser application/json"}, status_code=415)
            try:
                guard()
            except vpn.VpnError as e:
                return JSONResponse({"vpn": False, "error": str(e)}, status_code=503)
            # Perfil escolhido no browser (cabeçalho X-Profile); sem cabeçalho vale o primeiro.
            pid = request.headers.get("x-profile")
            if pid is None:
                request.state.profile = profiles.all()[0]["id"]
            elif profiles.get(pid):
                request.state.profile = pid
            elif not path.startswith("/api/profiles"):
                return JSONResponse({"error": "Esse perfil já não existe.", "profile": True}, status_code=400)
        return await call_next(request)

    # Adicionado por último = corre primeiro: Host estranho (DNS rebinding) nem chega à guarda.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.get("/api/vpn")
    def vpn_status():
        try:
            return {"ok": True, "interface": guard(), "error": None}
        except vpn.VpnError as e:
            return {"ok": False, "interface": None, "error": str(e)}

    @app.get("/api/profiles")
    def profiles_list():
        return profiles.all()

    def profile_fields(body: dict):
        return rules.validate({"profileName": body.get("name"), "profileAvatar": body.get("avatar")},
                              ["profileName", "profileAvatar"])

    @app.post("/api/profiles")
    async def profile_create(request: Request):
        clean, errors = profile_fields(await request.json())
        if errors:
            return invalid(errors)
        return profiles.create(clean["profileName"], clean["profileAvatar"])

    @app.post("/api/profiles/{profile_id}")
    async def profile_update(profile_id: str, request: Request):
        clean, errors = profile_fields(await request.json())
        if errors:
            return invalid(errors)
        p = profiles.update(profile_id, clean["profileName"], clean["profileAvatar"])
        return p or JSONResponse({"error": "Perfil desconhecido."}, status_code=404)

    @app.post("/api/profiles/{profile_id}/delete")
    def profile_delete(profile_id: str):
        if not profiles.delete(profile_id):
            return JSONResponse({"error": "Não dá para apagar: o perfil não existe ou é o único."}, status_code=409)
        catalogs.pop(profile_id, None)
        return {"ok": True}

    @app.get("/api/session")
    def session():
        if not zlib.logged_in:
            return {"loggedIn": False}
        try:
            p = zlib.profile()
        except ZLibError:  # tokens expirados ou revogados
            zlib.clear_tokens()
            store.clear()
            return {"loggedIn": False}
        return {"loggedIn": True, "downloadsToday": p.get("downloads_today"), "downloadsLimit": p.get("downloads_limit")}

    @app.post("/api/login")
    async def login(request: Request):
        clean, errors = rules.validate(await request.json(), ["email", "password"])
        if errors:
            return invalid(errors)
        try:
            user = zlib.login(clean["email"], clean["password"])
        except ZLibError as e:
            return JSONResponse({"error": f"A Z-Library recusou o login: {e}"}, status_code=401)
        tokens = (str(user["id"]), user["remix_userkey"])
        zlib.set_tokens(*tokens)
        store.set(*tokens)
        return session()

    @app.post("/api/logout")
    def logout():
        zlib.clear_tokens()
        store.clear()
        return {"loggedIn": False}

    @app.get("/api/languages")
    def languages():
        if not languages_cache:
            languages_cache.update(zlib.languages())
        return languages_cache

    @app.get("/api/search")
    def search(request: Request):
        clean, errors = rules.validate(dict(request.query_params),
                                       ["query", "language", "extension", "yearFrom", "yearTo", "page", "author"])
        if errors:
            return invalid(errors)
        if not zlib.logged_in:
            return need_login()
        try:
            res = zlib.search(
                clean["query"],
                extensions=[clean["extension"]] if clean["extension"] else [],
                languages=[clean["language"]] if clean["language"] else [],
                year_from=clean["yearFrom"], year_to=clean["yearTo"],
                page=clean["page"] or 1, limit=SEARCH_LIMIT,
            )
        except ZLibError as e:
            if "denied" in str(e).lower() or "login" in str(e).lower():
                return need_login()
            return JSONResponse({"error": f"A Z-Library não respondeu: {e}"}, status_code=502)
        found = res["books"]
        if clean["author"]:  # a API não filtra por autor: pesquisa-se o nome e ficam só os livros desse autor
            found = [b for b in found if same_author(clean["author"], b.get("author"))]
        # hasMore pelo que a API devolveu, não pelo filtrado: a página seguinte pode ter mais livros do autor
        # Edições repetidas (traduções com o mesmo título, outros formatos, reedições) num só cartão.
        prefer = langs.code(clean["language"]) if clean["language"] else None
        return {"books": group_cards([card(b) for b in found], prefer), "hasMore": len(res["books"]) >= SEARCH_LIMIT}

    @app.get("/api/book/{book_id}/{book_hash}")
    def book(book_id: str, book_hash: str):
        clean, errors = rules.validate({"bookId": book_id, "bookHash": book_hash}, ["bookId", "bookHash"])
        if errors:
            return invalid(errors)
        try:
            d = zlib.book(clean["bookId"], clean["bookHash"])
            # Outras edições do mesmo livro: outros formatos desta + outras línguas/edições (com sessão).
            editions = list(zlib.formats(d["id"], d["hash"]))
            if zlib.logged_in:
                editions += other_editions(zlib, d)
        except ZLibError as e:
            return JSONResponse({"error": f"A Z-Library não respondeu: {e}"}, status_code=502)
        return {
            **card(d),
            "synopsis": plain(d.get("description"), limit=1500),
            "publisher": d.get("publisher") or None,
            "pages": d.get("pages") or None,
            "categories": [c.split(" - ")[-1] for c in (d.get("categories") or {}).values()] if isinstance(d.get("categories"), dict) else [],
            "editions": list({b["id"]: card(b) for b in editions if b.get("id") and b["id"] != d["id"]}.values()),
        }

    @app.post("/api/download")
    async def download(request: Request):
        body = await request.json()
        clean, errors = rules.validate({"bookId": body.get("id"), "bookHash": body.get("hash")}, ["bookId", "bookHash"])
        if errors:
            return invalid(errors)
        if not zlib.logged_in:
            return need_login()
        try:
            d = zlib.book(clean["bookId"], clean["bookHash"])
        except ZLibError as e:
            return JSONResponse({"error": f"A Z-Library não respondeu: {e}"}, status_code=502)
        # Livro já descarregado por qualquer perfil: o Downloads reutiliza o ficheiro e só o junta a este perfil.
        return {"jobId": downloads.start(d, on_done=mine(request).add_file)}

    @app.get("/api/download/{job_id}")
    def download_status(job_id: str):
        job = downloads.get(job_id)
        return job or JSONResponse({"error": "Download desconhecido."}, status_code=404)

    @app.get("/api/kobo/usb")
    def kobo_usb_status():
        v = kobo_usb.detect(volumes)
        return {"connected": v is not None, "name": v.name if v else None, "kepubify": kobo_usb.kepubify_path() is not None}

    def source(body: dict) -> Path | None:
        """O livro a enviar: um download acabado (jobId) ou um ficheiro da biblioteca (file).
        Nunca um caminho vindo do browser: o nome só vale dentro da pasta de downloads."""
        if body.get("jobId"):
            job = downloads.get(str(body["jobId"]))
            return Path(job["path"]) if job and job["status"] == "done" else None
        return library.resolve(download_folder, str(body.get("file") or ""))

    NOT_FOUND = {"error": "Esse livro não existe na pasta de downloads ou o download ainda não acabou."}

    @app.get("/api/library")
    def library_list(request: Request):
        return library.list_books(download_folder, mine(request).library())

    @app.get("/api/library/cover")
    def library_cover(file: str):
        path = library.resolve(download_folder, file)
        found = library.cover(path) if path else None
        if not found:
            return Response(status_code=404)
        return Response(found[0], media_type=found[1], headers={"Cache-Control": "max-age=3600"})

    @app.post("/api/library/delete")
    async def library_delete(request: Request):
        my = mine(request)
        path = library.resolve(download_folder, str((await request.json()).get("file") or ""))
        if not path or path.name not in my.library():
            return JSONResponse(NOT_FOUND, status_code=404)
        my.remove_file(path.name)
        name = None
        if not profiles.owners(path.name):  # só vai para o Lixo quando nenhum outro perfil o tem
            try:
                name = library.trash(path, trash_dir)
            except OSError as e:
                my.add_file(path.name)
                return JSONResponse({"error": f"Não consegui mover para o Lixo: {e}"}, status_code=500)
        catalog(request).invalidate()  # as recomendações dependem dos livros descarregados
        return {"ok": True, "trashed": name}

    @app.get("/api/likes")
    def likes_list(request: Request):
        return mine(request).likes()

    @app.get("/api/likes/{book_id}")
    def like_status(book_id: str, request: Request):
        clean, errors = rules.validate({"bookId": book_id}, ["bookId"])
        return invalid(errors) if errors else {"liked": mine(request).is_liked(clean["bookId"])}

    @app.post("/api/likes")
    async def like_set(request: Request):
        body = await request.json()
        clean, errors = rules.validate({"bookId": body.get("id"), "bookHash": body.get("hash")}, ["bookId", "bookHash"])
        if errors:
            return invalid(errors)
        liked = body.get("liked") is True
        if liked:
            try:  # título e autor vêm da Z-Library, não do browser
                d = zlib.book(clean["bookId"], clean["bookHash"])
            except ZLibError as e:
                return JSONResponse({"error": f"A Z-Library não respondeu: {e}"}, status_code=502)
            c = card(d)
            mine(request).set_like({k: c[k] for k in ("id", "hash", "title", "author", "language", "cover", "extension")}, True)
        else:
            mine(request).set_like({"id": clean["bookId"]}, False)
        catalog(request).invalidate()
        return {"liked": liked}

    @app.get("/api/kobo/books")
    def kobo_books(request: Request):
        return mine(request).kobo()

    @app.post("/api/kobo/sync")
    async def kobo_sync(request: Request):
        v = kobo_usb.detect(volumes)
        if not v:
            return JSONResponse({"error": "Liga o Kobo por cabo para sincronizar."}, status_code=409)
        try:
            books = await run_in_threadpool(tastes.read_kobo, v)
        except (OSError, sqlite3.Error) as e:
            return JSONResponse({"error": f"Não consegui ler a biblioteca do Kobo: {e}"}, status_code=500)
        # Cada livro do Kobo ligado à Z-Library (capa, id para o coração); sem sessão ou sem resultado fica só o título.
        def resolve_all():
            with ThreadPoolExecutor(8) as pool:
                return list(pool.map(lambda b: catalog(request).resolve(b, []), books))

        found = await run_in_threadpool(resolve_all)
        for b, c in zip(books, found):
            if c:
                b.update({k: c[k] for k in ("id", "hash", "cover", "extension")})
        snapshot = mine(request).save_kobo(books)
        catalog(request).invalidate()
        return snapshot

    @app.get("/api/settings")
    def settings_get(request: Request):
        return {"searchFilters": mine(request).filters()}

    @app.post("/api/settings")
    async def settings_set(request: Request):
        filters = (await request.json()).get("searchFilters") or {}
        clean, errors = rules.validate(filters, ["language", "extension", "yearFrom", "yearTo"])
        if errors:
            return invalid(errors)
        saved = mine(request).save_filters({k: "" if v is None else str(v) for k, v in clean.items()})
        catalog(request).invalidate()  # a língua do filtro decide que edição aparece nas filas
        return {"searchFilters": saved}

    @app.get("/api/gemini")
    def gemini_status():
        return {"configured": bool(store.get_gemini())}

    @app.post("/api/gemini")
    async def gemini_set(request: Request):
        clean, errors = rules.validate(await request.json(), ["geminiKey"])
        if errors:
            return invalid(errors)
        store.set_gemini(clean["geminiKey"])
        for c in catalogs.values():
            c.invalidate()
        return {"configured": True}

    @app.post("/api/gemini/clear")
    def gemini_clear():
        store.set_gemini(None)
        for c in catalogs.values():
            c.invalidate()
        return {"configured": False}

    @app.post("/api/kobo/usb")
    async def kobo_usb_copy(request: Request):
        path = source(await request.json())
        if not path:
            return JSONResponse(NOT_FOUND, status_code=404)
        v = kobo_usb.detect(volumes)
        if not v:
            return JSONResponse({"error": "O Kobo já não está ligado por cabo."}, status_code=409)
        try:
            return await run_in_threadpool(kobo_usb.copy, path, v)
        except OSError as e:
            return JSONResponse({"error": f"Não consegui copiar para o Kobo: {e}"}, status_code=500)

    @app.post("/api/kobo/usb/eject")
    async def kobo_usb_eject():
        v = kobo_usb.detect(volumes)
        if not v:
            return {"ok": True}
        try:
            await run_in_threadpool(kobo_usb.eject, v)
        except RuntimeError as e:
            return JSONResponse({"error": str(e)}, status_code=500)
        return {"ok": True}

    @app.post("/api/kobo")
    async def send_to_kobo(request: Request):
        body = await request.json()
        clean, errors = rules.validate({"koboKey": str(body.get("key") or "").upper()}, ["koboKey"])
        if errors:
            return invalid(errors)
        path = source(body)
        if not path:
            return JSONResponse(NOT_FOUND, status_code=404)
        try:
            message = await run_in_threadpool(kobo.send, kobo_http, path, clean["koboKey"])
        except kobo.KoboError as e:
            key_problem = str(e).startswith("Código")
            return JSONResponse({"error": str(e), "fields": {"koboKey": str(e)} if key_problem else None}, status_code=400)
        except httpx.HTTPError as e:
            return JSONResponse({"error": f"O send.djazz.xyz não respondeu: {e}"}, status_code=502)
        return {"ok": True, "message": message}

    @app.get("/api/home")
    def home(request: Request):
        try:
            return catalog(request).home()
        except Exception as e:  # Z-Library em baixo ou domínio mudou: mensagem clara em vez de 500
            return JSONResponse({"error": f"A Z-Library não respondeu: {e}"}, status_code=502)

    @app.get("/api/cover")
    def cover(u: str):
        url = urlparse(u)
        if url.scheme != "https" or not (url.hostname or "").endswith(COVER_HOSTS):
            return JSONResponse({"error": "Capa fora do CDN da Z-Library"}, status_code=400)
        key = cover_cache / hashlib.sha256(u.encode()).hexdigest()
        ctype = key.with_suffix(".type")
        if not key.exists():
            r = zlib.http.get(u)  # cliente com a guarda de VPN
            if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
                return Response(status_code=404)
            cover_cache.mkdir(parents=True, exist_ok=True)
            key.write_bytes(r.content)
            ctype.write_text(r.headers["content-type"])
        return Response(key.read_bytes(), media_type=ctype.read_text(), headers={"Cache-Control": "max-age=86400"})

    return app


def mount_web(app: FastAPI) -> FastAPI:
    # Por último: o mount em "/" apanha tudo, por isso tem de vir depois de todas as rotas /api.
    if DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
    return app


def build() -> FastAPI:
    """Fábrica para o uvicorn (--factory): importar o módulo não toca no Keychain."""
    legacy.migrate()  # dados do tempo em que a app se chamava zlib-web
    return mount_web(create_app())


def main() -> None:
    threading.Timer(1.0, webbrowser.open, [f"http://localhost:{PORT}"]).start()
    uvicorn.run(build(), host=HOST, port=PORT)
