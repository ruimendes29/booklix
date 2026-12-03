"""Interpretador das regras partilhadas (shared/rules.json); o frontend tem o gémeo em web/src/rules.js."""
import json
import re
from pathlib import Path

RULES_FILE = Path(__file__).resolve().parents[2] / "shared" / "rules.json"
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
INT = re.compile(r"^-?\d+$")


def load(path: Path = RULES_FILE) -> dict:
    rules = json.loads(path.read_text(encoding="utf-8"))
    for key, r in rules.items():
        need = {"text": ["maxLength"], "email": ["maxLength"], "password": ["maxLength"],
                "int": ["min", "max"], "enum": ["values"]}.get(r["type"])
        if need is None or any(n not in r for n in need):
            raise ValueError(f"Regra '{key}' incompleta: tipo {r['type']} precisa de {need}")
    return rules


RULES = load()


def check(key: str, value) -> tuple[object, str | None]:
    """Devolve (valor limpo, erro ou None)."""
    r = RULES[key]
    v = "" if value is None else str(value)
    if r["type"] != "password":
        v = v.strip()
    if v == "":
        return None, ("Obrigatório." if r.get("required") else None)
    t = r["type"]
    if t == "int":
        if not INT.match(v):
            return None, "Tem de ser um número inteiro."
        n = int(v)
        return (n, None) if r["min"] <= n <= r["max"] else (None, f"Entre {r['min']} e {r['max']}.")
    if t == "enum":
        return (v, None) if v in r["values"] else (None, "Valor inválido.")
    if len(v) > r["maxLength"]:
        return None, f"No máximo {r['maxLength']} caracteres."
    if len(v) < r.get("minLength", 0):
        return None, f"No mínimo {r['minLength']} caracteres."
    if t == "email" and not EMAIL.match(v):
        return None, "Email inválido."
    if "pattern" in r and not re.search(r["pattern"], v):
        return None, r.get("message", "Valor inválido.")
    return v, None


def validate(data: dict, keys: list[str]) -> tuple[dict, dict]:
    """Valida as chaves pedidas; devolve (limpos, erros por campo)."""
    clean, errors = {}, {}
    for k in keys:
        clean[k], err = check(k, data.get(k))
        if err:
            errors[k] = err
    return clean, errors
