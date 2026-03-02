from __future__ import annotations

import unittest

from crypto_news_mcp.models import build_digest_item, normalize_post


class ModelsTests(unittest.TestCase):
    def test_normalize_post(self) -> None:
        post = {
            "id": 9,
            "title": "ETH ETF update",
            "url": "https://example.com/eth",
            "published_at": "2026-03-02T00:00:00Z",
            "kind": "news",
            "source": {"title": "ExampleSource"},
            "currencies": [{"code": "eth"}],
        }
        normalized = normalize_post(post)
        self.assertEqual(normalized["id"], 9)
        self.assertEqual(normalized["source"], "ExampleSource")
        self.assertEqual(normalized["currencies"], ["ETH"])

    def test_build_digest_item_score(self) -> None:
        post = {
            "id": 11,
            "title": "Macro data supports BTC",
            "url": "https://example.com/btc",
            "published_at": "2026-03-02T00:00:00Z",
            "source": {"title": "Desk"},
            "currencies": [{"code": "BTC"}],
            "votes": {"positive": 9, "negative": 1, "important": 2},
        }
        digest = build_digest_item(post)
        self.assertEqual(digest["signal_score"], 12)
        self.assertEqual(digest["sentiment_hint"], "strong_positive")


if __name__ == "__main__":
    unittest.main()
