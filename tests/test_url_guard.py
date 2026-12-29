import os
import socket
import unittest
from unittest.mock import patch

from app.services import url_guard


class URLGuardTests(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("SMH_ALLOW_PRIVATE_SOURCES")
        os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = "0"

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SMH_ALLOW_PRIVATE_SOURCES", None)
        else:
            os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = self.old

    def test_loopback_variants(self):
        for url in ("http://127.0.0.1", "http://127.1", "http://2130706433",
                    "http://0.0.0.0", "http://169.254.169.254", "http://[::ffff:127.0.0.1]"):
            with self.subTest(url=url), self.assertRaises(url_guard.UnsafeURL):
                url_guard.validate_url(url)

    def test_lan_exception(self):
        os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = "lan"
        self.assertEqual(url_guard.validate_url("http://192.168.1.19:8096"), "http://192.168.1.19:8096")
        with self.assertRaises(url_guard.UnsafeURL):
            url_guard.validate_url("http://127.0.0.1")

    def test_dns_private_is_blocked(self):
        info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]
        with patch("app.services.url_guard.socket.getaddrinfo", return_value=info):
            with self.assertRaises(url_guard.UnsafeURL):
                url_guard.validate_url("http://media.example")

    def test_public_example_is_allowed(self):
        info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
        with patch("app.services.url_guard.socket.getaddrinfo", return_value=info):
            self.assertEqual(url_guard.validate_url("http://example.com"), "http://example.com")

    def test_reserved_outside_home_network_stays_blocked(self):
        with self.assertRaises(url_guard.UnsafeURL):
            url_guard.validate_url("http://192.0.0.1:8096")

    def test_dns_home_network_is_allowed_without_switch(self):
        info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.19", 0))]
        with patch("app.services.url_guard.socket.getaddrinfo", return_value=info):
            self.assertEqual(url_guard.validate_url("http://media.example:8123"), "http://media.example:8123")

    def test_switch_still_allows_other_private_addresses(self):
        os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = "1"
        self.assertEqual(url_guard.validate_url("http://198.18.0.1:8096"), "http://198.18.0.1:8096")

    def test_ipv6_unique_local_stays_blocked_without_switch(self):
        with self.assertRaises(url_guard.UnsafeURL):
            url_guard.validate_url("http://[fd00::1]:8096")


if __name__ == "__main__":
    unittest.main()
