"""Punkt 2: Ein gesperrtes Umleitungsziel darf vor dem Abruf gestoppt werden."""
import io
import unittest
from unittest.mock import patch

import requests

from app.services import http_guard, url_guard


def _response(request, location, status=302):
    response = requests.Response()
    response.status_code = status
    response.url = request.url
    response.request = request
    response.headers["Location"] = location
    response.raw = io.BytesIO(b"ok")
    return response


class RecordingAdapter(requests.adapters.BaseAdapter):
    def __init__(self, location):
        self.location = location
        self.urls = []

    def send(self, request, **kwargs):
        self.urls.append(request.url)
        if request.url.endswith("/start"):
            return _response(request, self.location)
        return _response(request, "", status=200)

    def close(self):
        pass


class RemainingHTTPGuardTests(unittest.TestCase):
    def test_blocked_redirect_is_not_requested(self):
        adapter = RecordingAdapter("http://169.254.169.254/gesperrt")
        with patch.object(http_guard._GuardedSession, "get_adapter", return_value=adapter):
            with self.assertRaises(url_guard.UnsafeURL):
                http_guard.get("http://93.184.216.34/start")
        print(f"ANZEIGE: Start=http://93.184.216.34/start; Ziel={adapter.location}; Anfragen={adapter.urls}")
        self.assertEqual(adapter.urls, ["http://93.184.216.34/start"])

    def test_allowed_redirect_still_works(self):
        adapter = RecordingAdapter("http://93.184.216.35/ziel")
        with patch.object(http_guard._GuardedSession, "get_adapter", return_value=adapter):
            response = http_guard.get("http://93.184.216.34/start")
        print(f"ANZEIGE: erlaubte_Umleitung_status={response.status_code}; Anfragen={adapter.urls}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(adapter.urls, ["http://93.184.216.34/start", "http://93.184.216.35/ziel"])


if __name__ == "__main__":
    unittest.main()
