"""Pruefung von Zieladressen fuer serverseitige HTTP-Abrufe."""
import ipaddress
import os
import socket
from urllib.parse import urlsplit


class UnsafeURL(ValueError):
    pass


def private_allowed() -> bool:
    return os.environ.get("SMH_ALLOW_PRIVATE_SOURCES", "0").lower() in ("1", "true", "yes", "lan", "local")


def _address(value):
    address = ipaddress.ip_address(value.split("%", 1)[0])
    return address.ipv4_mapped if address.version == 6 and address.ipv4_mapped else address


def _home_network(address) -> bool:
    return address.version == 4 and (
        address in ipaddress.ip_network("10.0.0.0/8") or
        address in ipaddress.ip_network("172.16.0.0/12") or
        address in ipaddress.ip_network("192.168.0.0/16")
    )


def _check_address(address):
    if address.is_loopback or address.is_link_local or address.is_unspecified or address.is_multicast:
        raise UnsafeURL("Lokale Zieladresse ist gesperrt")
    if (address.is_private or address.is_reserved) and not _home_network(address) and not private_allowed():
        raise UnsafeURL("Zieladresse ist gesperrt")


def validate_url(url: str) -> str:
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise UnsafeURL("Ungueltige URL") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UnsafeURL("Nur http/https mit Host erlaubt")
    if parsed.username or parsed.password:
        raise UnsafeURL("Zugangsdaten in URL nicht erlaubt")
    host = parsed.hostname.rstrip(".")
    try:
        address = _address(host)
    except ValueError:
        address = None
    if address is not None:
        _check_address(address)
        return url
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURL("Host nicht aufloesbar") from exc
    addresses = {_address(info[4][0]) for info in infos}
    if not addresses:
        raise UnsafeURL("Keine Adresse gefunden")
    for address in addresses:
        _check_address(address)
    return url
