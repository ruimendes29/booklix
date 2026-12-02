"""Livros já descarregados: os ficheiros em ~/Books/zlib, sem base de dados."""
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from . import epub, langs

BOOK_EXTENSIONS = {".epub", ".pdf", ".mobi", ".azw3", ".fb2", ".txt"}


def resolve(folder: Path, name: str) -> Path | None:
    """O ficheiro `name` dentro de `folder`, ou None. Nunca sai da pasta (sem '/', '..' nem ocultos)."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = folder / name
    if path.suffix.lower() not in BOOK_EXTENSIONS or not path.is_file() or path.resolve().parent != folder.resolve():
        return None
    return path


def entry(path: Path) -> dict:
    author, _, title = path.stem.partition(" - ")
    if not title:  # sem autor no nome
        author, title = "", path.stem
    code = epub.language(path) if path.suffix == ".epub" else None
    stat = path.stat()
    return {
        "file": path.name,
        "title": title,
        "author": author,
        "extension": path.suffix[1:].lower(),
        "size": stat.st_size,
        "downloadedAt": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        "language": {"code": code.upper(), "name": langs.NAMES_PT.get(code, code)} if code else None,
        "cover": f"/api/library/cover?file={quote(path.name)}" if path.suffix == ".epub" else None,
    }


def list_books(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return []
    books = [p for p in folder.iterdir() if resolve(folder, p.name)]
    return [entry(p) for p in sorted(books, key=lambda p: p.stat().st_mtime, reverse=True)]


TRASH = Path.home() / ".Trash"
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}


def cover(path: Path) -> tuple[bytes, str] | None:
    """Capa de um EPUB: <meta name="cover">, item com properties="cover-image", ou uma imagem com "cover" no nome."""
    if path.suffix != ".epub":
        return None
    try:
        with zipfile.ZipFile(path) as z:
            container = z.read("META-INF/container.xml").decode("utf-8", "replace")
            opf_path = re.search(r'full-path="([^"]+)"', container).group(1)
            opf = z.read(opf_path).decode("utf-8", "replace")
            base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
            items = {m.group("id"): m.group(0) for m in re.finditer(r'<item\b[^>]*\bid="(?P<id>[^"]+)"[^>]*>', opf)}
            href = None
            meta = re.search(r'<meta\b[^>]*name="cover"[^>]*content="([^"]+)"', opf) or re.search(r'<meta\b[^>]*content="([^"]+)"[^>]*name="cover"', opf)
            candidates = ([items.get(meta.group(1), "")] if meta else []) + [i for i in items.values() if "cover-image" in i]
            for item in candidates:
                m = re.search(r'href="([^"]+)"', item)
                if m and Path(m.group(1)).suffix.lower() in IMAGE_TYPES:
                    href = base + m.group(1)
                    break
            if not href:
                href = next((n for n in z.namelist() if "cover" in n.lower() and Path(n).suffix.lower() in IMAGE_TYPES), None)
            if not href:
                return None
            return z.read(href), IMAGE_TYPES[Path(href).suffix.lower()]
    except (zipfile.BadZipFile, KeyError, AttributeError, OSError):
        return None


def trash(path: Path, trash_dir: Path = TRASH) -> str:
    """Move para o Lixo do macOS (recuperável), sem escrever por cima de nada lá."""
    trash_dir.mkdir(exist_ok=True)
    dest, n = trash_dir / path.name, 2
    while dest.exists():
        dest = trash_dir / f"{path.stem} ({n}){path.suffix}"
        n += 1
    path.rename(dest)
    return dest.name
