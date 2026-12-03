"""Gostos do Rui: livros marcados com coração e os livros que estão no Kobo (último sync).

Guardados em ~/.config/booklix/ em JSON; só títulos, autores e estado de leitura.
"""
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FOLDER = Path.home() / ".config" / "booklix"
READ_STATUS = {0: "unread", 1: "reading", 2: "finished"}


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)  # escrita atómica: um crash nunca deixa o ficheiro a meio


DEFAULT_FILTERS = {"language": "english", "extension": "epub", "yearFrom": "", "yearTo": ""}


class Tastes:
    def __init__(self, folder: Path = FOLDER):
        self.likes_file = folder / "likes.json"
        self.kobo_file = folder / "kobo_books.json"
        self.settings_file = folder / "settings.json"
        self.library_file = folder / "library.json"

    # --- biblioteca: nomes dos ficheiros que este perfil descarregou (os ficheiros são partilhados) ---

    def library(self) -> list[str]:
        return _load(self.library_file, [])

    def set_library(self, files: list[str]) -> None:
        _save(self.library_file, list(dict.fromkeys(files)))

    def add_file(self, file: str) -> None:
        if file not in self.library():
            self.set_library([*self.library(), file])

    def remove_file(self, file: str) -> None:
        self.set_library([f for f in self.library() if f != file])

    # --- definições (filtros da pesquisa), no servidor para valerem em qualquer browser ---

    def filters(self) -> dict:
        return {**DEFAULT_FILTERS, **_load(self.settings_file, {}).get("searchFilters", {})}

    def save_filters(self, filters: dict) -> dict:
        data = _load(self.settings_file, {})
        data["searchFilters"] = {k: filters.get(k) or "" for k in DEFAULT_FILTERS}
        _save(self.settings_file, data)
        return self.filters()

    # --- gostos ---

    def likes(self) -> list[dict]:
        return sorted(_load(self.likes_file, {}).values(), key=lambda b: b["likedAt"], reverse=True)

    def is_liked(self, book_id: int) -> bool:
        return str(book_id) in _load(self.likes_file, {})

    def set_like(self, book: dict, liked: bool) -> None:
        data = _load(self.likes_file, {})
        if liked:
            data[str(book["id"])] = {**book, "likedAt": datetime.now(timezone.utc).isoformat()}
        else:
            data.pop(str(book["id"]), None)
        _save(self.likes_file, data)

    # --- Kobo ---

    def kobo(self) -> dict:
        return _load(self.kobo_file, {"syncedAt": None, "books": []})

    def save_kobo(self, books: list[dict]) -> dict:
        snapshot = {"syncedAt": datetime.now(timezone.utc).isoformat(), "books": books}
        _save(self.kobo_file, snapshot)
        return snapshot


def read_kobo(volume: Path) -> list[dict]:
    """Livros na base de dados do Kobo (.kobo/KoboReader.sqlite), só em leitura: nunca escreve no Kobo."""
    db = volume / ".kobo" / "KoboReader.sqlite"
    if not db.is_file():
        raise FileNotFoundError("O Kobo ligado não tem a base de dados .kobo/KoboReader.sqlite.")
    con = sqlite3.connect(f"{db.as_uri()}?mode=ro&immutable=1", uri=True)
    try:
        rows = con.execute(
            """SELECT Title, Attribution, ReadStatus, ___PercentRead, Language
               FROM content WHERE ContentType = 6 AND Title IS NOT NULL AND Title != ''
               ORDER BY DateLastRead DESC"""
        ).fetchall()
    finally:
        con.close()
    seen, books = set(), []
    for title, author, status, percent, language in rows:
        key = (title.strip().lower(), (author or "").strip().lower())
        if key in seen:
            continue
        seen.add(key)
        books.append({"title": title.strip(), "author": (author or "").strip(), "status": READ_STATUS.get(status, "unread"),
                      "percent": int(percent or 0), "language": (language or "").lower() or None})
    return books
