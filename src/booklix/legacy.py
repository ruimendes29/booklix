"""A app chamava-se zlib-web: na primeira execução como Booklix, os dados antigos passam para os sítios novos."""
from pathlib import Path

import keyring

HOME = Path.home()
MOVES = [  # (antigo, novo)
    (HOME / ".config" / "zlib-web", HOME / ".config" / "booklix"),
    (HOME / ".cache" / "zlib-web", HOME / ".cache" / "booklix"),
    (HOME / "Books" / "zlib", HOME / "Books" / "Booklix"),
]
SECRETS = ("remix_userid", "remix_userkey", "gemini_api_key")


def migrate(moves=MOVES, old_service: str = "zlib-web", new_service: str = "booklix") -> None:
    for old, new in moves:
        if old.is_dir() and not new.exists():  # nunca por cima de dados novos
            new.parent.mkdir(parents=True, exist_ok=True)
            old.rename(new)
    for name in SECRETS:
        value = keyring.get_password(old_service, name)
        if value and not keyring.get_password(new_service, name):
            keyring.set_password(new_service, name, value)
        if value:
            keyring.delete_password(old_service, name)
