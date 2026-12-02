"""Tokens da Z-Library no Keychain do macOS. A palavra-passe nunca é guardada."""
import keyring

SERVICE = "zlib-web"


class KeychainStore:
    def get(self) -> tuple[str, str] | None:
        uid, key = keyring.get_password(SERVICE, "remix_userid"), keyring.get_password(SERVICE, "remix_userkey")
        return (uid, key) if uid and key else None

    def set(self, uid: str, key: str) -> None:
        keyring.set_password(SERVICE, "remix_userid", uid)
        keyring.set_password(SERVICE, "remix_userkey", key)

    def clear(self) -> None:
        for name in ("remix_userid", "remix_userkey"):
            try:
                keyring.delete_password(SERVICE, name)
            except keyring.errors.PasswordDeleteError:
                pass

    # Chave da API do Gemini, também no Keychain.
    def get_gemini(self) -> str | None:
        return keyring.get_password(SERVICE, "gemini_api_key")

    def set_gemini(self, key: str | None) -> None:
        if key:
            keyring.set_password(SERVICE, "gemini_api_key", key)
        else:
            try:
                keyring.delete_password(SERVICE, "gemini_api_key")
            except keyring.errors.PasswordDeleteError:
                pass


class MemoryStore:
    """Para os testes."""

    def __init__(self, tokens=None, gemini=None):
        self.tokens = tokens
        self.gemini = gemini

    def get_gemini(self):
        return self.gemini

    def set_gemini(self, key):
        self.gemini = key or None

    def get(self):
        return self.tokens

    def set(self, uid, key):
        self.tokens = (uid, key)

    def clear(self):
        self.tokens = None
