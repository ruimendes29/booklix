"""Perfis da mesma conta (estilo Netflix): nome e avatar; cada um tem os seus gostos, Kobo, filtros e biblioteca.

Os ficheiros dos livros ficam numa só pasta partilhada; cada perfil guarda só os nomes dos que descarregou.
Guardados em ~/.config/booklix/profiles.json e ~/.config/booklix/profiles/<id>/.
"""
import secrets
import threading
from pathlib import Path

from . import tastes
from .tastes import _load, _save

LEGACY = ("likes.json", "kobo_books.json", "settings.json")


class Profiles:
    def __init__(self, folder: Path, library_files):
        """library_files(): nomes dos livros já na pasta de downloads (para migrar a instalação antiga)."""
        self.folder = folder
        self.file = folder / "profiles.json"
        self.lock = threading.Lock()
        self._tastes: dict[str, tastes.Tastes] = {}
        if not self.file.exists():
            self._migrate(library_files())

    def _migrate(self, files: list[str]) -> None:
        """Primeira vez: um perfil com os gostos, o Kobo, os filtros e os livros que já existiam."""
        first = self.create("Eu", "cat")
        dest = self.folder / "profiles" / first["id"]
        for name in LEGACY:
            if (self.folder / name).exists():
                (self.folder / name).replace(dest / name)
        self.tastes(first["id"]).set_library(files)

    def all(self) -> list[dict]:
        return _load(self.file, {"profiles": []})["profiles"]

    def get(self, profile_id: str | None) -> dict | None:
        return next((p for p in self.all() if p["id"] == profile_id), None)

    def create(self, name: str, avatar: str) -> dict:
        with self.lock:
            data = _load(self.file, {"profiles": []})
            p = {"id": secrets.token_hex(4), "name": name, "avatar": avatar}
            data["profiles"].append(p)
            (self.folder / "profiles" / p["id"]).mkdir(parents=True, exist_ok=True)
            _save(self.file, data)
        return p

    def update(self, profile_id: str, name: str, avatar: str) -> dict | None:
        with self.lock:
            data = _load(self.file, {"profiles": []})
            p = next((p for p in data["profiles"] if p["id"] == profile_id), None)
            if p:
                p.update(name=name, avatar=avatar)
                _save(self.file, data)
        return p

    def delete(self, profile_id: str) -> bool:
        """Apaga o perfil e os seus gostos; os ficheiros dos livros ficam na pasta (podem ser de outros perfis)."""
        with self.lock:
            data = _load(self.file, {"profiles": []})
            keep = [p for p in data["profiles"] if p["id"] != profile_id]
            if len(keep) == len(data["profiles"]) or not keep:
                return False  # não existe, ou é o último (fica sempre pelo menos um)
            _save(self.file, {**data, "profiles": keep})
        self._tastes.pop(profile_id, None)
        d = self.folder / "profiles" / profile_id
        for f in d.glob("*.json"):
            f.unlink()
        d.rmdir()
        return True

    def tastes(self, profile_id: str) -> tastes.Tastes:
        if profile_id not in self._tastes:
            self._tastes[profile_id] = tastes.Tastes(self.folder / "profiles" / profile_id)
        return self._tastes[profile_id]

    def owners(self, file: str) -> list[str]:
        """Perfis que têm este livro na biblioteca."""
        return [p["id"] for p in self.all() if file in self.tastes(p["id"]).library()]
