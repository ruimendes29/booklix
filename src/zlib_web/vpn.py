"""Guarda de VPN: nenhum pedido sai se o tráfego não passar por um túnel.

Independente do fornecedor: só olha para a interface que o kernel usa na rota
por omissão (IPv4 e, se existir, IPv6). macOS.
"""
import re
import subprocess

TUNNEL_PREFIXES = ("utun", "ipsec", "ppp", "tun", "wg")


class VpnError(RuntimeError):
    pass


def parse_interface(route_output: str) -> str | None:
    """Interface de `route -n get default`; None se não houver rota."""
    m = re.search(r"^\s*interface:\s*(\S+)", route_output, re.M)
    return m.group(1) if m else None


def _route(*family: str) -> str:
    # Rota que o kernel escolhe de facto; a tabela tem também um default via en0 com pior métrica.
    r = subprocess.run(["route", "-n", "get", *family, "default"], capture_output=True, text=True, timeout=5)
    return r.stdout + r.stderr


def check(route4: str, route6: str) -> str:
    """Devolve a interface do túnel; levanta VpnError se IPv4 ou IPv6 saírem fora dele."""
    iface4 = parse_interface(route4)
    if iface4 is None:
        raise VpnError("Sem rota de rede. Liga-te à internet e à VPN.")
    if not iface4.startswith(TUNNEL_PREFIXES):
        raise VpnError(f"O tráfego sai pela {iface4} sem VPN. Liga a VPN.")
    iface6 = parse_interface(route6)  # None = sem IPv6, logo sem fuga
    if iface6 is not None and not iface6.startswith(TUNNEL_PREFIXES):
        raise VpnError(f"O IPv6 sai pela {iface6} fora da VPN (fuga IPv6). Desliga o IPv6 ou ativa-o na VPN.")
    return iface4


def require() -> str:
    return check(_route(), _route("-inet6"))
