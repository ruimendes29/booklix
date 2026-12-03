"""Recomendações com o Gemini (mesmo modelo do B-Side), a partir dos livros descarregados e dos populares.

O pedido sai do servidor local, pela guarda de VPN. Só vão títulos, autores e línguas; nunca ficheiros.
"""
import json
from collections.abc import Callable

import httpx

from . import vpn

MODEL = "gemini-flash-lite-latest"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

_BOOK = {
    "type": "OBJECT",
    "properties": {"title": {"type": "STRING"}, "author": {"type": "STRING"}, "reason": {"type": "STRING"}},
    "required": ["title", "author", "reason"],
}
SCHEMA = {
    "type": "OBJECT",
    "properties": {"featured": _BOOK, "recommendations": {"type": "ARRAY", "items": _BOOK}},
    "required": ["featured", "recommendations"],
}


class GeminiError(RuntimeError):
    pass


def client(guard: Callable[[], object] = vpn.require, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=30, event_hooks={"request": [lambda _r: guard()]}, transport=transport)


def prompt(downloaded: list[dict], popular: list[dict], n: int, liked: list[dict] = (), kobo: list[dict] = ()) -> str:
    def line(b):
        lang = (b.get("language") or {}).get("name")
        return f"- {b.get('title')} — {b.get('author') or '?'}" + (f" ({lang})" if lang else "")

    status = {"finished": "lido", "reading": "a ler", "unread": "por ler"}
    mine = "\n".join(line(b) for b in downloaded[:40]) or "(ainda nenhum)"
    loved = "\n".join(line(b) for b in liked[:40]) or "(nenhum)"
    shelf = "\n".join(f"- {b['title']} — {b.get('author') or '?'} [{status.get(b.get('status'), 'por ler')}]" for b in kobo[:80]) or "(sem sync)"
    pop = "\n".join(line(b) for b in popular[:60])
    return f"""És um livreiro. Recomenda {n} livros a este leitor e escolhe um deles para destaque.

Livros de que o leitor disse que gosta (o sinal mais forte):
{loved}

Livros no Kobo dele (lido = acabou, a ler = a meio):
{shelf}

Livros que o leitor já descarregou:
{mine}

Livros populares agora:
{pop}

Regras:
- Se o leitor já descarregou livros, baseia-te nos gostos dele; dá preferência aos populares que combinam com esses gostos e completa com outros livros conhecidos do mesmo estilo.
- Se ainda não descarregou nada, baseia-te na popularidade.
- Dá mais peso aos livros de que gosta e aos que acabou de ler no Kobo.
- Nunca recomendes um livro que ele já descarregou ou que já está no Kobo.
- Título e autor exatamente como são conhecidos, na língua em que o leitor costuma ler.
- "reason": uma frase em português de Portugal, até 110 caracteres, a dizer porquê (ex.: "Porque gostaste de Orgulho e Preconceito").
"""


def recommend(http: httpx.Client, key: str, downloaded: list[dict], popular: list[dict], n: int = 12,
              liked: list[dict] = (), kobo: list[dict] = ()) -> dict:
    body = {
        "contents": [{"parts": [{"text": prompt(downloaded, popular, n, liked, kobo)}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA, "temperature": 0.7},
    }
    r = http.post(URL, headers={"x-goog-api-key": key}, json=body)
    if r.status_code in (400, 401, 403):
        raise GeminiError("O Gemini recusou a chave. Confirma a chave da API nas definições.")
    r.raise_for_status()
    try:
        data = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        picks = [b for b in data["recommendations"] if b.get("title")]
        featured = data["featured"] if data["featured"].get("title") else (picks[0] if picks else None)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise GeminiError(f"Resposta do Gemini inesperada: {e}")
    return {"featured": featured, "recommendations": picks[:n]}
