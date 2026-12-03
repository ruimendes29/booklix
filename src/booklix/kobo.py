"""Enviar um EPUB para o Kobo através do send.djazz.xyz (send2ereader).

O browser do Kobo gera o código de 4 letras (POST /generate); aqui só se faz o upload com esse código.
O site converte para KEPUB porque a chave foi criada com o User-Agent do Kobo.
"""
from collections.abc import Callable
from pathlib import Path

import httpx

from . import vpn

URL = "https://send.djazz.xyz/upload"
MAX_SIZE = 800 * 1024 * 1024  # limite do send2ereader


class KoboError(RuntimeError):
    pass


def client(guard: Callable[[], object] = vpn.require, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=120, event_hooks={"request": [lambda _r: guard()]}, transport=transport)


def send(http: httpx.Client, path: Path, key: str) -> str:
    """Envia o ficheiro; devolve a mensagem do site. Levanta KoboError com a mensagem dele se recusar."""
    if path.stat().st_size > MAX_SIZE:
        raise KoboError("O ficheiro passa dos 800 MB que o send.djazz.xyz aceita.")
    with path.open("rb") as f:
        r = http.post(URL, data={"key": key.upper(), "kepubify": "on"},
                      files={"file": (path.name, f, "application/epub+zip")})
    text = r.text.strip()
    if r.status_code != 200:
        if "unknown key" in text.lower():
            raise KoboError("Código desconhecido ou expirado. Atualiza a página send.djazz.xyz no Kobo e escreve o código novo.")
        raise KoboError(text or f"O send.djazz.xyz respondeu HTTP {r.status_code}.")
    return text
