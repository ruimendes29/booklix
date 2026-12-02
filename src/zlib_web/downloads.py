"""Downloads em segundo plano: um thread por livro, progresso consultado pelo frontend."""
import html
import re
import secrets
import threading
import time
from pathlib import Path

from . import epub, langs, vpn

FOLDER = Path.home() / "Books" / "zlib"
VPN_RECHECK = 2.0  # segundos entre verificações da VPN durante o download


def safe_name(author: str, title: str, ext: str) -> str:
    """'Autor - Título.epub' sem caracteres proibidos no macOS/Kobo, sem '..' e com tamanho limitado."""
    base = html.unescape(f"{author} - {title}" if author else title)
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", base)
    base = re.sub(r"\s+", " ", base).strip(" .") or "livro"
    return f"{base[:150].rstrip(' .')}.{ext}"


def unique(path: Path) -> Path:
    n = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


class Downloads:
    def __init__(self, zlib, guard=vpn.require, folder: Path = FOLDER):
        self.zlib, self.guard, self.folder = zlib, guard, folder
        self.jobs: dict[str, dict] = {}
        self.lock = threading.Lock()

    def start(self, book: dict) -> str:
        with self.lock:
            for job_id, j in self.jobs.items():  # o mesmo livro já a descarregar: não gasta outro download
                if j["bookId"] == book["id"] and j["status"] in ("preparing", "downloading"):
                    return job_id
            job_id = secrets.token_hex(8)
            self.jobs[job_id] = {"id": job_id, "bookId": book["id"], "title": html.unescape(book.get("title") or ""),
                                 "status": "preparing", "done": 0, "total": 0, "error": None}
        threading.Thread(target=self._run, args=(job_id, book), daemon=True).start()
        return job_id

    def get(self, job_id: str) -> dict | None:
        return self.jobs.get(job_id)

    def _update(self, job_id: str, **kw) -> None:
        with self.lock:
            self.jobs[job_id].update(kw)

    def _finish(self, job_id: str, book: dict, dest: Path, reused: bool) -> None:
        result = {"status": "done", "file": dest.name, "path": str(dest), "size": dest.stat().st_size, "reused": reused}
        if dest.suffix == ".epub":
            found = epub.language(dest)
            expected = langs.code(book.get("language"))
            result["epubLanguage"] = {"code": found.upper(), "name": langs.NAMES_PT.get(found, found)} if found else None
            result["languageMatches"] = (found == expected) if found and expected else None
        self._update(job_id, **result)

    def _run(self, job_id: str, book: dict) -> None:
        try:
            known = self.folder / safe_name(book.get("author") or "", book.get("title") or "", (book.get("extension") or "epub").lower())
            if known.is_file() and known.stat().st_size > 0:
                # Já descarregado antes: usa o ficheiro e não gasta um download do limite diário.
                self._finish(job_id, book, known, reused=True)
                return
            f = self.zlib.download_link(book["id"], book["hash"])
            ext = (f.get("extension") or book.get("extension") or "epub").lower()
            self.folder.mkdir(parents=True, exist_ok=True)
            dest = unique(self.folder / safe_name(book.get("author") or "", book.get("title") or "", ext))
            self._update(job_id, status="downloading")
            last_check = time.monotonic()

            def progress(done: int, total: int) -> None:
                nonlocal last_check
                # A VPN pode cair a meio de um ficheiro grande: verificar e abortar.
                if time.monotonic() - last_check > VPN_RECHECK:
                    self.guard()
                    last_check = time.monotonic()
                self._update(job_id, done=done, total=total)

            self.zlib.download(f["downloadLink"], dest, progress)
            self._finish(job_id, book, dest, reused=False)
        except vpn.VpnError as e:
            self._update(job_id, status="error", error=f"Download cancelado: {e}")
        except Exception as e:  # limite diário, link expirado, rede
            self._update(job_id, status="error", error=str(e))
