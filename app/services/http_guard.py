"""Gepruefte HTTP-Abrufe mit URL-, DNS- und Redirect-Kontrolle."""
import socket

import requests

from . import url_guard


class _GuardedSession(requests.Session):
    def __init__(self):
        super().__init__()
        self.trust_env = False

    def send(self, request: requests.PreparedRequest, **kwargs):
        url_guard.validate_url(request.url)
        return super().send(request, **kwargs)


def request(method: str, url: str, **kwargs):
    url_guard.validate_url(url)
    kwargs.setdefault("proxies", {})
    with _GuardedSession() as session:
        return session.request(method, url, **kwargs)


def get(url: str, **kwargs):
    return request("GET", url, **kwargs)


def post(url: str, **kwargs):
    kwargs.setdefault("allow_redirects", False)
    return request("POST", url, **kwargs)
