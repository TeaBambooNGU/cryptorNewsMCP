from __future__ import annotations

import unittest

import httpx

from crypto_news_mcp.config import Settings
from crypto_news_mcp.cryptopanic_client import CryptoPanicClient
from crypto_news_mcp.errors import CryptoNewsError


class CryptoPanicClientTests(unittest.TestCase):
    def test_get_posts_success(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/api/developer/v2/posts/")
            self.assertEqual(request.url.params.get("auth_token"), "token")
            self.assertEqual(request.url.params.get("currencies"), "BTC,ETH")
            self.assertEqual(request.url.params.get("regions"), "en")
            self.assertEqual(request.url.params.get("kind"), "news")
            return httpx.Response(
                200,
                json={
                    "count": 1,
                    "results": [
                        {
                            "id": 1,
                            "title": "BTC breaks resistance",
                            "url": "https://example.com/news/1",
                        }
                    ],
                    "next": None,
                    "previous": None,
                },
            )

        client = CryptoPanicClient(
            settings=Settings(auth_token="token"),
            http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        )
        payload = client.get_posts(currencies="BTC,ETH", region="en", kind="news")
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["id"], 1)

    def test_get_posts_auth_failed(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "Invalid token"})

        client = CryptoPanicClient(
            settings=Settings(auth_token="bad-token"),
            http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        )
        with self.assertRaises(CryptoNewsError) as cm:
            client.get_posts()
        self.assertEqual(cm.exception.code, "AUTH_FAILED")


if __name__ == "__main__":
    unittest.main()
