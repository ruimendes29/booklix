"""Página inicial: populares + detalhe de cada um (para a língua e as categorias), agrupados em filas."""
import html
import re
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from . import langs

TTL = 6 * 3600
POPULAR_ROW = 30
MIN_ROW = 4
MAX_CATEGORY_ROWS = 8
GENRE_ROW = 30

# Filas por género: a API não filtra por categoria, por isso pesquisa-se o género por popularidade
# e só ficam os livros cuja categoria da Z-Library contém uma das palavras.
GENRES = [
    ("Fantasia", "fantasy", ("Fantasy",)),
    ("Ficção científica", "science fiction", ("Science Fiction",)),
    ("Policial e thriller", "thriller mystery", ("Thriller", "Mystery", "Crime")),
    ("Romance", "romance novel", ("Romance",)),
    ("Terror", "horror", ("Horror",)),
    ("Clássicos", "classic novel", ("Classics",)),
    ("Literatura", "literary fiction", ("Literary", "Fiction - General")),
    ("História", "history", ("History",)),
    ("Biografias e memórias", "biography memoir", ("Biograph", "Memoir")),
    ("Ciência", "science", ("Science (General)", "Physics", "Biology", "Astronomy", "Chemistry")),
    ("Filosofia", "philosophy", ("Philosophy",)),
    ("Psicologia", "psychology", ("Psychology",)),
    ("Negócios e economia", "business", ("Business", "Economics")),
    ("Autoajuda", "self help", ("Self-Help",)),
    ("Informática", "programming", ("Computers",)),
]


def plain(text: str | None, limit: int = 320) -> str:
    """Sinopse em HTML → texto simples (o frontend nunca usa v-html)."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + "…"


def top_category(categories) -> str | None:
    """{'555': 'Romance - Contemporary Romance'} → 'Romance'."""
    if isinstance(categories, dict) and categories:
        return next(iter(categories.values())).split(" - ")[0].strip() or None
    return None


def words(text: str | None) -> set[str]:
    """Palavras sem acentos nem pontuação: 'Saramago, Josè' → {'saramago', 'jose'}."""
    plain_text = unicodedata.normalize("NFKD", html.unescape(text or "")).encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z0-9]+", plain_text))


def same_author(wanted: str, author: str | None) -> bool:
    """Todas as palavras do nome procurado (com 3+ letras) estão no autor do livro, em qualquer ordem."""
    want = {w for w in words(wanted) if len(w) >= 3}
    return bool(want) and want <= words(author)


def short_title(title: str) -> str:
    """'Atomic Habits: An Easy...' → 'atomic habits' (subtítulos longos estragam a pesquisa)."""
    return re.split(r"[:(\[]", html.unescape(title or ""))[0].strip().lower()


def group_key(book: dict) -> tuple:
    """Mesmo livro = mesmo título curto e mesmos nomes de autor (qualquer ordem, sem acentos)."""
    return (" ".join(sorted(words(short_title(book.get("title"))))),
            frozenset(w for w in words(book.get("author")) if len(w) >= 3))


def group_cards(cards: list[dict], prefer_lang: str | None = None) -> list[dict]:
    """Junta edições repetidas num cartão; mostra a da língua preferida, depois EPUB; `editions` = quantas há."""
    groups: dict[tuple, list[dict]] = {}
    for c in cards:
        groups.setdefault(group_key(c), []).append(c)

    def rank(c):
        lang = (c.get("language") or {}).get("code", "").lower()
        return (bool(prefer_lang) and lang == prefer_lang, c.get("extension") == "epub")

    return [{**max(g, key=rank), "editions": len(g)} for g in groups.values()]


def norm(text: str | None) -> str:
    return re.sub(r"[^a-z0-9 ]", "", html.unescape(text or "").lower()).strip()


def card(d: dict) -> dict:
    return {
        "id": d["id"],
        "hash": d["hash"],
        "title": html.unescape(d.get("title") or ""),
        "author": html.unescape(d.get("author") or ""),
        "year": d.get("year") or None,
        "cover": f"/api/cover?u={quote(d['cover'], safe='')}" if d.get("cover") else None,
        "language": langs.label(d.get("language")),
        "extension": (d.get("extension") or "").lower() or None,
        "size": d.get("filesizeString"),
        "category": top_category(d.get("categories")),
    }


class Catalog:
    def __init__(self, zlib, workers: int = 8, library=lambda: [], recommender=None, owned=lambda: [],
                 prefer_lang=lambda: None, details: dict | None = None):
        """library(): livros descarregados (library.list_books); recommender(baixados, populares) → dict ou None;
        owned(): títulos que o Rui já tem noutro sítio (Kobo), para não os recomendar."""
        self.zlib = zlib
        self.workers = workers
        self.library = library
        self.owned = owned
        self.prefer_lang = prefer_lang  # código ISO da língua do filtro guardado (ex.: "en"), para agrupar edições
        self.recommender = recommender
        self._home: tuple[float, dict] | None = None
        # shortcut: cache só em memória; reiniciar o servidor volta a pedir ~100 detalhes. Passar a disco se incomodar.
        self._details: dict[int, dict] = {} if details is None else details  # partilhada entre perfis

    def detail(self, book: dict) -> dict | None:
        if book["id"] not in self._details:
            try:
                self._details[book["id"]] = self.zlib.book(book["id"], book["hash"])
            except Exception:
                return None  # um livro que falha não estraga a página
        return self._details[book["id"]]

    def invalidate(self) -> None:
        self._home = None

    def genre_row(self, genre, languages: set[str]) -> dict | None:
        title, query, keywords = genre
        try:
            found = self.zlib.search(query, order="popular", limit=50)["books"]
        except Exception:
            return None
        books, seen = [], set()
        for b in found:
            cats = " ".join((b.get("categories") or {}).values()) if isinstance(b.get("categories"), dict) else ""
            lang = (b.get("language") or "").lower()
            key = norm(b.get("title"))[:40]
            if any(k.lower() in cats.lower() for k in keywords) and (not languages or lang in languages) and key not in seen:
                seen.add(key)
                books.append(card(b))
        return {"title": title, "books": books[:GENRE_ROW]} if len(books) >= MIN_ROW else None

    def resolve(self, pick: dict, popular: list[dict]) -> dict | None:
        """Livro sugerido pelo Gemini (título + autor) → cartão real da Z-Library."""
        want = norm(pick.get("title"))
        if not want:
            return None
        for c in popular:
            if want in norm(c["title"]) or norm(c["title"]) in want:
                return c
        if not self.zlib.logged_in:
            return None
        try:
            found = self.zlib.search(f"{pick['title']} {pick.get('author', '')}", limit=10)["books"]
        except Exception:
            return None
        short = want.split(" ")[:3]
        author = norm(pick.get("author")).split(" ")[-1:]  # apelido
        lang = (pick.get("language") or "").split("-")[0].lower()  # 'en-us' → 'en'

        exact = re.sub(r"[^\w ]", "", html.unescape(pick.get("title") or "").lower()).strip()

        def score(b):  # mesma língua, título exato e mesmo autor primeiro (evita traduções e outros volumes)
            # \w mantém letras de qualquer alfabeto: "第四翼Fourth wing" não conta como "Fourth Wing" exato.
            title = re.sub(r"[^\w ]", "", html.unescape(b.get("title") or "").lower()).strip()
            return ((bool(lang) and langs.code(b.get("language")) == lang) * 4 + (title == exact) * 3
                    + title.startswith(exact) * 2  # "Fourth Wing (The Empyrean)" sim; "Onyx Storm: … Fourth Wing" não
                    + (bool(author) and author[0] in norm(b.get("author"))))

        matches = [b for b in found if all(w in norm(b.get("title")) for w in short)]
        return card(max(matches, key=score)) if matches else None

    def home(self) -> dict:
        downloaded = self.library()
        signature = tuple(b["file"] for b in downloaded)
        if self._home and time.time() - self._home[0] < TTL and self._home[2] == signature:
            return self._home[1]
        popular = self.zlib.most_popular()
        with ThreadPoolExecutor(self.workers) as pool:
            details = [d for d in pool.map(self.detail, popular) if d]
        cards = [card(d) for d in details]

        # Línguas em que o Rui lê (dos livros descarregados), mais inglês; filtram as filas por género.
        languages = {"english"} | {n.lower() for b in downloaded if b.get("language")
                                   for n, c in langs.CODES.items() if c == b["language"]["code"].lower() and " " not in n}

        rows, featured = [], None
        if self.recommender:
            rec = None
            try:
                rec = self.recommender(downloaded, cards)
            except Exception:
                rec = None  # sem recomendações a página continua a funcionar
            if rec:
                owned = {norm(b["title"]) for b in downloaded} | {norm(t) for t in self.owned()}
                with ThreadPoolExecutor(self.workers) as pool:
                    resolved = list(pool.map(lambda p: (p, self.resolve(p, cards)), rec["recommendations"]))
                picks, seen = [], set()
                for pick, c in resolved:
                    if c and c["id"] not in seen and norm(c["title"]) not in owned:
                        seen.add(c["id"])
                        picks.append({**c, "reason": pick.get("reason")})
                if picks:
                    rows.append({"title": "Recomendados para ti", "books": picks})
                top = self.resolve(rec["featured"], cards) if rec.get("featured") else None
                top = top or (picks[0] if picks else None)
                if top:
                    d = self.detail(top) or {}
                    featured = {**top, "synopsis": plain(d.get("description")), "reason": (rec.get("featured") or {}).get("reason")}

        if not featured:
            src = next((d for d in details if d.get("description") and d.get("cover")), None)
            featured = {**card(src), "synopsis": plain(src.get("description"))} if src else None

        rows.append({"title": "Mais populares", "books": cards[:POPULAR_ROW]})
        if self.zlib.logged_in:
            with ThreadPoolExecutor(self.workers) as pool:
                rows += [r for r in pool.map(lambda g: self.genre_row(g, languages), GENRES) if r]
        else:  # sem sessão não há pesquisa: categorias só dos populares
            by_cat = defaultdict(list)
            for c in cards:
                if c["category"]:
                    by_cat[c["category"]].append(c)
            cat_rows = sorted((r for r in by_cat.items() if len(r[1]) >= MIN_ROW), key=lambda r: -len(r[1]))
            rows += [{"title": name, "books": books} for name, books in cat_rows[:MAX_CATEGORY_ROWS]]

        prefer = self.prefer_lang()
        rows = [{**r, "books": group_cards(r["books"], prefer)} for r in rows]  # sem edições repetidas na mesma fila
        result = {"featured": featured, "rows": rows}
        self._home = (time.time(), result, signature)
        return result
