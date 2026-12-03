"""App desktop: liga a VPN (e desliga-a ao fechar, se foi ela a ligar), faz o build do frontend só quando mudou, arranca o servidor e mostra tudo numa janela.

Fechar a janela fecha o servidor. A VPN continua a ser verificada pela guarda em cada pedido, como no browser.
"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

from . import legacy, vpn
from .server import DIST, HOST, PORT, build

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"
DATA = Path.home() / ".cache" / "booklix"
ICON = Path(__file__).with_name("booklix.ico")
SURFSHARK = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Surfshark" / "Surfshark.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # npm sem abrir consolas no Windows


def needs_build() -> bool:
    """Há código do frontend mais recente do que o último build?"""
    index = DIST / "index.html"
    if not index.exists():
        return True
    built = index.stat().st_mtime
    sources = [*(WEB / "src").rglob("*"), *(WEB / "public").rglob("*"), WEB / "index.html", WEB / "package.json", WEB / "vite.config.js",
               ROOT / "shared" / "rules.json"]
    return any(p.is_file() and p.stat().st_mtime > built for p in sources)


def build_web() -> None:
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("Falta o Node.js (npm) para preparar a interface.")
    if not (WEB / "node_modules").is_dir():
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=WEB, check=True, creationflags=NO_WINDOW)
    subprocess.run([npm, "run", "build"], cwd=WEB, check=True, creationflags=NO_WINDOW)


SURFSHARK_SCRIPT = Path(__file__).with_name("surfshark.ps1")


def surfshark(action: str) -> str:
    """Carrega em Quick-connect/Disconnect na app Surfshark (UI Automation; não há CLI no Windows)."""
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SURFSHARK_SCRIPT), action],
                       capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(r.stdout.strip() or r.stderr.strip())
    return r.stdout.strip()


def vpn_on() -> bool:
    try:
        vpn.require()
        return True
    except vpn.VpnError:
        return False


class Vpn:
    """Liga a Surfshark ao abrir, se estiver desligada; ao fechar, desliga só se foi a app que a ligou.
    A guarda continua a decidir: até haver túnel a app fica bloqueada."""

    def __init__(self):
        self.ours = False
        self.thread = threading.Thread(target=self._connect, daemon=True)

    def _connect(self) -> None:
        if vpn_on() or sys.platform != "win32" or not SURFSHARK.exists():
            return
        self.ours = True  # antes de carregar: se a app fechar a meio da ligação, desliga na mesma
        try:
            print(f"{time.ctime()}: Surfshark connect: {surfshark('connect')}", file=sys.stderr)
        except Exception as e:
            print(f"{time.ctime()}: Surfshark connect falhou: {e}", file=sys.stderr)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.thread.join(timeout=60)
        if self.ours:
            try:
                print(f"{time.ctime()}: Surfshark disconnect: {surfshark('disconnect')}", file=sys.stderr)
            except Exception as e:
                print(f"{time.ctime()}: Surfshark disconnect falhou: {e}", file=sys.stderr)


def port_in_use() -> bool:
    with socket.socket() as s:
        return s.connect_ex((HOST, PORT)) == 0


def start_server() -> None:
    """Servidor numa thread; se a porta já está ocupada, é outro Booklix aberto e a janela usa essa."""
    if port_in_use():
        return
    server = uvicorn.Server(uvicorn.Config(build(), host=HOST, port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return
        time.sleep(0.1)
    raise RuntimeError(f"O servidor não arrancou na porta {PORT}.")


ERROR_PAGE = """<body style="background:#000;color:#f8fafc;font-family:system-ui;padding:32px">
<h2>O Booklix não conseguiu abrir</h2><p>{}</p><p style="color:#94a3b8">Detalhes em {}</p></body>"""


def main() -> None:
    import webview

    legacy.migrate()  # antes de criar ~/.cache/booklix, senão a cache antiga (perfil escolhido) fica para trás
    DATA.mkdir(parents=True, exist_ok=True)
    log = DATA / "desktop.log"
    # App de janela, sem consola: o uvicorn, a VPN e os erros vão sempre para o log.
    sys.stdout = sys.stderr = open(log, "a", encoding="utf-8", buffering=1)
    surf = Vpn()
    surf.start()
    try:
        if needs_build():
            build_web()
        start_server()
        window = {"url": f"http://localhost:{PORT}"}
    except Exception as e:
        print(f"{time.ctime()}: {e!r}", file=sys.stderr)
        window = {"html": ERROR_PAGE.format(e, log)}
    if sys.platform == "win32":  # ID próprio: a barra de tarefas mostra o ícone do Booklix, não o do Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Booklix")
    webview.create_window("Booklix", width=1280, height=820, min_size=(420, 560), background_color="#000000", **window)
    # Não privado e com pasta própria: o perfil escolhido (localStorage) fica guardado entre aberturas.
    webview.start(private_mode=False, storage_path=str(DATA / "webview"), icon=str(ICON))
    surf.stop()  # janela fechada


if __name__ == "__main__":
    main()
