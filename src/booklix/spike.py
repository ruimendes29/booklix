"""Fase 1: confirma os endpoints da eapi contra a API real e guarda respostas em tests/fixtures.

Uso:  uv run booklix-spike [--domain z-library.sk] [--download]
A palavra-passe é pedida no terminal e não é guardada. As fixtures não levam dados pessoais.
"""
import argparse
import getpass
import json
import os
from pathlib import Path

from . import vpn
from .api import DEFAULT_DOMAIN, ZLib

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
# Pesquisa de teste com uma obra em domínio público.
QUERY = "Pride and Prejudice Jane Austen"
PROFILE_KEEP = {"downloads_today", "downloads_limit", "isPremium"}


def save(name: str, data) -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))


def show(label: str, books: list[dict]) -> None:
    print(f"\n== {label}: {len(books)} livros")
    for b in books[:5]:
        print(f"  [{b.get('language', '?')}] [{b.get('extension', '?')}] {b.get('title')} — {b.get('author')}")
    if books:
        print("  campos:", ", ".join(sorted(books[0])))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", default=os.environ.get("ZLIB_DOMAIN", DEFAULT_DOMAIN))
    ap.add_argument("--download", action="store_true", help="descarrega 1 EPUB (gasta 1 do limite diário)")
    args = ap.parse_args()

    vpn.require()
    print("VPN ok.")
    z = ZLib(args.domain)
    email = os.environ.get("ZLIB_EMAIL") or input("Email da Z-Library: ")
    z.login(email, getpass.getpass("Palavra-passe: "))
    print("Login ok.")

    profile = z.profile()
    save("profile", {k: v for k, v in profile.items() if k in PROFILE_KEEP})
    print(f"Downloads hoje: {profile.get('downloads_today')}/{profile.get('downloads_limit')}")

    results = z.search(QUERY)["books"]
    save("search", results)
    show("search", results)

    for name, fn in (("most_popular", z.most_popular), ("recently", z.recently)):
        try:
            books = fn()
            save(name, books)
            show(name, books)
        except Exception as e:  # spike: regista e continua para ver os outros endpoints
            print(f"\n== {name}: FALHOU — {e}")

    if not results:
        return
    first = results[0]
    detail = z.book(first["id"], first["hash"])
    save("book", detail)
    print("\n== book: campos:", ", ".join(sorted(detail)))
    print("   categorias:", detail.get("categories"), "| língua:", detail.get("language"))

    if args.download:
        f = z.download_link(first["id"], first["hash"])
        save("file", {**f, "downloadLink": "<redacted>"})  # o link leva tokens da conta
        dest = FIXTURES / f"sample.{f.get('extension', 'epub')}"
        z.download(f["downloadLink"], dest, lambda d, t: print(f"\r   {d}/{t} bytes", end=""))
        print(f"\n== download: {dest.name} ({dest.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
