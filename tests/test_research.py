from __future__ import annotations

import unittest
from datetime import datetime, timezone

from crypto_news_mcp.research import (
    build_catalyst_watchlist,
    build_market_brief_from_signals,
    build_research_signals,
)


class ResearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 3, 2, 4, 0, tzinfo=timezone.utc)
        self.posts = [
            {
                "id": 1,
                "title": "SEC approves spot ETF filing update",
                "url": "https://example.com/1",
                "published_at": "2026-03-02T02:00:00Z",
                "domain": "reuters.com",
                "source": {"title": "Reuters"},
                "currencies": [{"code": "BTC"}],
                "votes": {"positive": 12, "negative": 1, "important": 3},
            },
            {
                "id": 2,
                "title": "Major exchange suffers exploit, withdrawals paused",
                "url": "https://example.com/2",
                "published_at": "2026-03-02T01:00:00Z",
                "domain": "coindesk.com",
                "source": {"title": "CoinDesk"},
                "currencies": [{"code": "ETH"}],
                "votes": {"positive": 1, "negative": 8, "important": 4},
            },
            {
                "id": 3,
                "title": "Macro inflation cools and risk assets rebound",
                "url": "https://example.com/3",
                "published_at": "2026-03-01T00:00:00Z",
                "domain": "theblock.co",
                "source": {"title": "The Block"},
                "currencies": [{"code": "BTC"}, {"code": "ETH"}],
                "votes": {"positive": 6, "negative": 2, "important": 1},
            },
        ]

    def test_build_research_signals_sorted(self) -> None:
        payload = build_research_signals(
            self.posts,
            currencies=["BTC", "ETH"],
            lookback_hours=48,
            min_score=-99,
            top_k=10,
            now=self.now,
        )
        self.assertEqual(payload["count"], 3)
        self.assertGreaterEqual(payload["items"][0]["signal_score"], payload["items"][1]["signal_score"])
        self.assertEqual(payload["items"][0]["event_type"], "regulation")

    def test_build_catalyst_watchlist_grouped(self) -> None:
        signals = build_research_signals(
            self.posts,
            currencies=["BTC", "ETH"],
            lookback_hours=48,
            min_score=-99,
            top_k=10,
            now=self.now,
        )["items"]
        watchlist = build_catalyst_watchlist(signals, currencies=["BTC", "ETH"], top_k=3)
        self.assertEqual(watchlist["count"], 2)
        self.assertIn("event_mix", watchlist["items"][0])

    def test_build_market_brief(self) -> None:
        signals = build_research_signals(
            self.posts,
            currencies=["BTC", "ETH"],
            lookback_hours=48,
            min_score=-99,
            top_k=10,
            now=self.now,
        )["items"]
        brief = build_market_brief_from_signals(signals, horizon="intraday")
        self.assertEqual(brief["horizon"], "intraday")
        self.assertIn("bull_case", brief)
        self.assertIn("what_to_watch_next_24h", brief)


if __name__ == "__main__":
    unittest.main()
