from __future__ import annotations

import unittest

import httpx

from crypto_news_mcp.config import Settings
from crypto_news_mcp.cryptopanic_client import CryptoPanicClient
from crypto_news_mcp.errors import CryptoNewsError


class CryptoPanicClientTests(unittest.TestCase):
    def test_build_query_params_omit_kind_all(self) -> None:
        client = CryptoPanicClient(settings=Settings(auth_token="token"))
        params = client.build_query_params(kind="all", region="en")
        self.assertNotIn("kind", params)
        self.assertEqual(params["regions"], "en")
        client.close()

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

    def test_get_posts_upstream_error_contains_status_and_body(self) -> None:
        def handler(_: httpx.Request) -> httpx.Response:
            return httpx.Response(500, text="Internal Server Error")

        client = CryptoPanicClient(
            settings=Settings(auth_token="token"),
            http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        )
        with self.assertRaises(CryptoNewsError) as cm:
            client.get_posts(kind="news")
        self.assertEqual(cm.exception.code, "UPSTREAM_ERROR")
        self.assertIn("status=500", cm.exception.message)
        self.assertIn("Internal Server Error", cm.exception.message)


if __name__ == "__main__":
    unittest.main()
