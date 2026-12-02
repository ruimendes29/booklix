"""Línguas: a Z-Library dá o nome em inglês ("English"), o EPUB dá o código (dc:language = "en")."""

CODES = {
    "english": "en", "portuguese": "pt", "german": "de", "spanish": "es", "french": "fr",
    "italian": "it", "dutch": "nl", "russian": "ru", "ukrainian": "uk", "polish": "pl",
    "chinese": "zh", "japanese": "ja", "korean": "ko", "arabic": "ar", "turkish": "tr",
    "romanian": "ro", "greek": "el", "swedish": "sv", "danish": "da", "norwegian": "no",
    "finnish": "fi", "czech": "cs", "hungarian": "hu", "hindi": "hi", "hebrew": "he",
    "persian": "fa", "indonesian": "id", "vietnamese": "vi", "catalan": "ca", "latin": "la",
    "brazilian portuguese": "pt", "brazilian": "pt", "traditional chinese": "zh", "norwegian bokmål": "nb",
    "bulgarian": "bg", "serbian": "sr", "croatian": "hr", "slovak": "sk", "slovenian": "sl",
    "lithuanian": "lt", "latvian": "lv", "estonian": "et", "icelandic": "is", "galician": "gl",
    "basque": "eu", "thai": "th",
}

# Variantes com o mesmo código ISO mas nome próprio (o código serve para comparar com o EPUB).
VARIANTS = {
    "brazilian portuguese": ("BR", "Português (Brasil)"),
    "brazilian": ("BR", "Português (Brasil)"),  # nos livros vem o nome curto
    "traditional chinese": ("ZH", "Chinês tradicional"),
}

# Nome em português para mostrar ao Rui.
NAMES_PT = {
    "en": "Inglês", "pt": "Português", "de": "Alemão", "es": "Espanhol", "fr": "Francês",
    "it": "Italiano", "nl": "Neerlandês", "ru": "Russo", "uk": "Ucraniano", "pl": "Polaco",
    "zh": "Chinês", "ja": "Japonês", "ko": "Coreano", "ar": "Árabe", "tr": "Turco",
    "ro": "Romeno", "el": "Grego", "sv": "Sueco", "da": "Dinamarquês", "no": "Norueguês",
    "fi": "Finlandês", "cs": "Checo", "hu": "Húngaro", "hi": "Hindi", "he": "Hebraico",
    "fa": "Persa", "id": "Indonésio", "vi": "Vietnamita", "ca": "Catalão", "la": "Latim",
    "nb": "Norueguês (bokmål)", "bg": "Búlgaro", "sr": "Sérvio", "hr": "Croata", "sk": "Eslovaco",
    "sl": "Esloveno", "lt": "Lituano", "lv": "Letão", "et": "Estónio", "is": "Islandês",
    "gl": "Galego", "eu": "Basco", "th": "Tailandês",
}


def code(name: str | None) -> str | None:
    """'English' → 'en'; desconhecida → None."""
    return CODES.get((name or "").strip().lower())


def label(name: str | None) -> dict | None:
    """Para o frontend: {'code': 'EN', 'name': 'Inglês'}; língua desconhecida mantém o nome original."""
    if not name:
        return None
    if v := VARIANTS.get(name.strip().lower()):
        return {"code": v[0], "name": v[1]}
    c = code(name)
    return {"code": (c or name[:3]).upper(), "name": NAMES_PT.get(c, name)}
