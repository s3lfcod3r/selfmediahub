"""Punkt 2: limit_body muss den Request-Body unveraendert weitergeben."""
import asyncio
import unittest

from starlette.requests import Request

from app.security import limit_body


def make_request(chunks):
    messages = [{"type": "http.request", "body": chunk, "more_body": True} for chunk in chunks]
    messages.append({"type": "http.request", "body": b"", "more_body": False})
    async def receive():
        return messages.pop(0) if messages else {"type": "http.disconnect"}
    scope = {"type": "http", "method": "POST", "path": "/", "headers": [],
             "client": ("127.0.0.1", 1234), "scheme": "http"}
    return Request(scope, receive)


class BodyTests(unittest.TestCase):
    def test_body_is_fully_replayed(self):
        req = make_request([b"abc", b"def"])
        asyncio.run(limit_body(req))
        body = asyncio.run(req.body())
        self.assertEqual(body, b"abcdef")


if __name__ == "__main__":
    unittest.main()
