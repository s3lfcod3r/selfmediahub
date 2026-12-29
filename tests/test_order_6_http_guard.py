"""Punkt 6: Jeder HTTP-Abruf und jede Umleitung wird geprueft."""
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.services import http_guard, url_guard


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:1/gesperrt")
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class HTTPGuardTests(unittest.TestCase):
    def setUp(self):
        self.old = os.environ.get("SMH_ALLOW_PRIVATE_SOURCES")
        os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = "lan"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        if self.old is None:
            os.environ.pop("SMH_ALLOW_PRIVATE_SOURCES", None)
        else:
            os.environ["SMH_ALLOW_PRIVATE_SOURCES"] = self.old

    def test_redirect_to_blocked_address_is_rejected(self):
        url = f"http://127.0.0.1:{self.server.server_port}/redirect"
        with self.assertRaises(url_guard.UnsafeURL):
            http_guard.get(url)

    def test_start_url_is_checked(self):
        with self.assertRaises(url_guard.UnsafeURL):
            http_guard.get("http://169.254.169.254/latest")


if __name__ == "__main__":
    unittest.main()
