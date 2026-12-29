"""Punkt 1: Heimnetz und beliebige Ports ohne Schalter; Bild-Proxy gibt 502."""
import os
import socket
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.routes import api
from app.services import url_guard


class RemainingURLGuardTests(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("SMH_ALLOW_PRIVATE_SOURCES")
        os.environ.pop("SMH_ALLOW_PRIVATE_SOURCES", None)

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SMH_ALLOW_PRIVATE_SOURCES", None)
        else:
            os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = self.old

    def test_home_network_and_arbitrary_ports_are_allowed_without_switch(self):
        urls = (
            "http://10.20.30.40:8096/bild.jpg",
            "http://172.16.0.10:32400/bild.jpg",
            "http://172.31.255.254:49152/bild.jpg",
            "http://192.168.1.19:8123/bild.jpg",
        )
        for url in urls:
            with self.subTest(url=url):
                result = url_guard.validate_url(url)
                self.assertEqual(result, url)
                print(f"ANZEIGE: Heimnetz_URL={url}; Ergebnis={result}")

    def test_arbitrary_ports_are_allowed_without_switch(self):
        url = "http://93.184.216.34:2222/bild.jpg"
        result = url_guard.validate_url(url)
        self.assertEqual(result, url)
        print(f"ANZEIGE: beliebiger_Port_URL={url}; Ergebnis={result}")
        info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
        with patch("app.services.url_guard.socket.getaddrinfo", return_value=info):
            url = "http://media.example:2222/bild.jpg"
            result = url_guard.validate_url(url)
            self.assertEqual(result, url)
            print(f"ANZEIGE: beliebiger_Port_DNS_URL={url}; Ergebnis={result}")

    def test_local_special_addresses_stay_blocked(self):
        urls = (
            "http://localhost:8096/bild.jpg",
            "http://127.0.0.1:8096/bild.jpg",
            "http://169.254.169.254/latest/meta-data",
            "http://0.0.0.0:8080/bild.jpg",
            "http://224.0.0.1:8096/bild.jpg",
            "http://192.0.0.1:8096/bild.jpg",
        )
        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(url_guard.UnsafeURL):
                    url_guard.validate_url(url)

    def test_image_route_turns_unsafe_url_into_502(self):
        with patch("app.routes.api.db.query", return_value=[{"image_url": "http://127.0.0.1:8096/bild.jpg", "source_ref": 1}]), \
             patch("app.routes.api.sources_service.auth_headers_for", return_value={}):
            with self.assertRaises(HTTPException) as caught:
                api.api_image(1)
        print(f"ANZEIGE: api_image_status={caught.exception.status_code}")
        self.assertEqual(caught.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
