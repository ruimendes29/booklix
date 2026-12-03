"""Guarda de VPN: nenhum pedido sai se o tráfego não passar por um túnel.

Independente do fornecedor: só olha para a interface que o kernel usa na rota
por omissão (IPv4 e, se existir, IPv6). macOS.
"""
import re
import subprocess
import sys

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
    return windows_require() if sys.platform == "win32" else check(_route(), _route("-inet6"))


# --- Windows: a interface que o Windows escolhe para um IP público (equivale ao `route get`), via iphlpapi ---

# Descrição do adaptador de um túnel (Surfshark WireGuard/OpenVPN, WireGuard, TAP, Wintun…); a placa Wi-Fi nunca bate.
WIN_TUNNEL = re.compile(r"wireguard|wintun|openvpn|tap-windows|surfshark|tunnel|vpn", re.I)
PROBE4, PROBE6 = "1.1.1.1", "2606:4700:4700::1111"  # só para escolher a rota: nenhum pacote é enviado


def _best_interface(ip: str) -> str | None:
    """Descrição do adaptador por onde sairia o tráfego para `ip`; None se não houver rota."""
    import ctypes
    import socket

    iphlpapi = ctypes.WinDLL("iphlpapi")
    if ":" in ip:  # sockaddr_in6: família, porta, flowinfo, endereço (16), scope
        addr = ctypes.create_string_buffer(28)
        ctypes.memmove(addr, socket.AF_INET6.to_bytes(2, "little"), 2)
        ctypes.memmove(ctypes.addressof(addr) + 8, socket.inet_pton(socket.AF_INET6, ip), 16)
    else:  # sockaddr_in: família, porta, endereço (4)
        addr = ctypes.create_string_buffer(16)
        ctypes.memmove(addr, socket.AF_INET.to_bytes(2, "little"), 2)
        ctypes.memmove(ctypes.addressof(addr) + 4, socket.inet_aton(ip), 4)
    index = ctypes.c_ulong()
    if iphlpapi.GetBestInterfaceEx(addr, ctypes.byref(index)) != 0:
        return None
    # MIB_IF_ROW2: Luid (8) + InterfaceIndex (4) + Guid (16) + Alias WCHAR[257] + Description WCHAR[257] + …
    row = ctypes.create_string_buffer(1352)
    ctypes.memmove(ctypes.addressof(row) + 8, ctypes.byref(index), 4)
    if iphlpapi.GetIfEntry2(row) != 0:
        return None
    return ctypes.wstring_at(ctypes.addressof(row) + 28 + 514, 256).split("\0")[0]


def check_windows(desc4: str | None, desc6: str | None) -> str:
    if desc4 is None:
        raise VpnError("Sem rota de rede. Liga-te à internet e à VPN.")
    if not WIN_TUNNEL.search(desc4):
        raise VpnError(f"O tráfego sai pela {desc4} sem VPN. Liga a VPN.")
    if desc6 is not None and not WIN_TUNNEL.search(desc6):
        raise VpnError(f"O IPv6 sai pela {desc6} fora da VPN (fuga IPv6). Desliga o IPv6 ou ativa-o na VPN.")
    return desc4


def _ipv6_blocked() -> bool:
    """A Surfshark deixa a rota IPv6 na Wi-Fi mas bloqueia o IPv6 na firewall (WinError 10013 no connect).
    Só se chega aqui com o IPv4 já no túnel; se o IPv6 não estiver bloqueado, sai um SYN para o Cloudflare e recusa-se."""
    import socket

    with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as s:
        s.settimeout(2)
        try:
            s.connect((PROBE6, 443))
        except PermissionError:
            return True  # bloqueado pela firewall antes de sair qualquer pacote
        except OSError:
            return False  # timeout ou recusado: o pacote saiu, logo há fuga
        return False


def windows_require() -> str:
    desc4, desc6 = _best_interface(PROBE4), _best_interface(PROBE6)
    check_windows(desc4, None)  # IPv4 primeiro: sem túnel nem se testa o IPv6
    if desc6 is not None and not WIN_TUNNEL.search(desc6) and _ipv6_blocked():
        desc6 = None
    return check_windows(desc4, desc6)
