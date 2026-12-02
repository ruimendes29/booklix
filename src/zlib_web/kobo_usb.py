"""Kobo ligado por cabo: aparece em /Volumes com a pasta oculta .kobo. Copiar o livro e ejetar."""
import shutil
import subprocess
import tempfile
from pathlib import Path

VOLUMES = Path("/Volumes")


def detect(volumes: Path = VOLUMES) -> Path | None:
    """Primeiro volume montado que seja um Kobo (tem .kobo/), ou None."""
    try:
        return next((v for v in sorted(volumes.iterdir()) if (v / ".kobo").is_dir()), None)
    except OSError:
        return None


def kepubify_path() -> str | None:
    return shutil.which("kepubify")


def _to_kepub(src: Path, out_dir: Path) -> Path | None:
    """Converte para .kepub.epub (melhor no Kobo); None se o kepubify não existir ou falhar."""
    exe = kepubify_path()
    if not exe:
        return None
    r = subprocess.run([exe, "-o", str(out_dir), str(src)], capture_output=True, text=True, timeout=300)
    out = out_dir / (src.name[: -len(".epub")] + ".kepub.epub")
    return out if r.returncode == 0 and out.exists() else None


def copy(src: Path, volume: Path) -> dict:
    """Copia o livro para a raiz do Kobo, em KEPUB se possível. Nunca escreve por cima de outro livro."""
    with tempfile.TemporaryDirectory() as tmp:
        converted = _to_kepub(src, Path(tmp)) if src.suffix == ".epub" else None
        book = converted or src
        dest = volume / book.name
        n = 2
        while dest.exists():
            stem = book.name.split(".")[0]
            dest = volume / f"{stem} ({n}){book.name[len(stem):]}"
            n += 1
        part = volume / f".{dest.name}.part"  # oculto até estar completo, para o Kobo não importar meio ficheiro
        try:
            shutil.copyfile(book, part)
            part.rename(dest)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
    return {"file": dest.name, "kepub": converted is not None}


def eject(volume: Path) -> None:
    r = subprocess.run(["diskutil", "eject", str(volume)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "Não consegui ejetar o Kobo.")
