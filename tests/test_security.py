"""Synthetische Tests fuer Proxy- und Body-Schutz."""
import asyncio
import unittest
from unittest.mock import patch

from starlette.requests import Request

from app.security import BodyTooLarge, is_cross_site, limit_body


def request(headers=(), chunks=()):
    messages = [{"type": "http.request", "body": chunk, "more_body": True} for chunk in chunks]
    messages.append({"type": "http.request", "body": b"", "more_body": False})
    async def receive():
        return messages.pop(0) if messages else {"type": "http.disconnect"}
    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers,
             "client": ("127.0.0.1", 1234), "scheme": "http"}
    return Request(scope, receive)


class SecurityTests(unittest.TestCase):
    def test_untrusted_forwarded_host_is_ignored(self):
        req = request([(b"origin", b"https://evil.example"), (b"host", b"app.example"),
                       (b"x-forwarded-host", b"evil.example")])
        with patch("app.security.config.TRUSTED_PROXIES", set()):
            self.assertTrue(is_cross_site(req))

    def test_trusted_forwarded_host_is_used(self):
        req = request([(b"origin", b"https://app.example"), (b"host", b"internal"),
                       (b"x-forwarded-host", b"app.example")])
        with patch("app.security.config.TRUSTED_PROXIES", {"127.0.0.1"}):
            self.assertFalse(is_cross_site(req))

    def test_chunked_body_is_limited(self):
        req = request(chunks=[b"x" * 600, b"x" * 600])
        with patch("app.security.MAX_BODY", 1000):
            with self.assertRaises(BodyTooLarge):
                asyncio.run(limit_body(req))

    def test_normal_body_is_allowed(self):
        req = request(chunks=[b"small"])
        with patch("app.security.MAX_BODY", 1000):
            asyncio.run(limit_body(req))


if __name__ == "__main__":
    unittest.main()
