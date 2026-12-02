"""Ler a língua (dc:language) de um EPUB."""
import re
import zipfile
from pathlib import Path

ROOTFILE = re.compile(r'<rootfile[^>]*full-path="([^"]+)"')
LANGUAGE = re.compile(r"<dc:language[^>]*>\s*([^<\s]+)\s*</dc:language>", re.I)


def language(path: Path) -> str | None:
    """Código de 2 letras em minúsculas ('en-US' → 'en'); None se não houver ou o ficheiro não for EPUB."""
    try:
        with zipfile.ZipFile(path) as z:
            m = ROOTFILE.search(z.read("META-INF/container.xml").decode("utf-8", "replace"))
            opf = z.read(m.group(1)).decode("utf-8", "replace") if m else ""
    except (zipfile.BadZipFile, KeyError, OSError):
        return None
    lang = LANGUAGE.search(opf)
    return lang.group(1).split("-")[0].lower() if lang else None
