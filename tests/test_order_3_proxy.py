"""Punkt 3: Vertrauter Proxy ohne X-Forwarded-Host nutzt Host."""
import unittest
from unittest.mock import patch

from starlette.requests import Request

from app.security import is_cross_site


class ProxyTests(unittest.TestCase):
    def test_missing_forwarded_host_falls_back_to_host(self):
        scope = {"type": "http", "method": "POST", "path": "/", "headers": [
            (b"origin", b"https://app.example"), (b"host", b"app.example")],
            "client": ("127.0.0.1", 1234), "scheme": "http"}
        req = Request(scope)
        with patch("app.security.config.TRUSTED_PROXIES", {"127.0.0.1"}):
            self.assertFalse(is_cross_site(req))


if __name__ == "__main__":
    unittest.main()
