"""Kobo ligado por cabo: aparece em /Volumes com a pasta oculta .kobo. Copiar o livro e ejetar."""
import shutil
import subprocess
import sys
import time
import tempfile
from pathlib import Path

VOLUMES = None if sys.platform == "win32" else Path("/Volumes")  # None = letras de unidade do Windows


def _drives() -> list[Path]:
    import ctypes
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    return [Path(f"{chr(65 + i)}:/") for i in range(2, 26) if mask >> i & 1]  # sem A: nem B:


def detect(volumes: Path | None = VOLUMES) -> Path | None:
    """Primeiro volume montado que seja um Kobo (tem .kobo/), ou None."""
    try:
        candidates = _drives() if volumes is None else sorted(volumes.iterdir())
        return next((v for v in candidates if (v / ".kobo").is_dir()), None)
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
    if sys.platform == "win32":  # o mesmo "Ejetar" do Explorador
        drive = str(volume)[:2]
        cmd = ["powershell", "-NoProfile", "-Command",
               f"(New-Object -ComObject Shell.Application).Namespace(17).ParseName('{drive}').InvokeVerb('Eject')"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        for _ in range(20):  # o Eject do Explorador é assíncrono
            if not Path(volume).exists():
                break
            time.sleep(0.5)
        if r.returncode != 0 or Path(volume).exists():
            raise RuntimeError((r.stderr or "").strip() or "Não consegui ejetar o Kobo. Ejeta-o no Explorador.")
        return
    r = subprocess.run(["diskutil", "eject", str(volume)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "Não consegui ejetar o Kobo.")
