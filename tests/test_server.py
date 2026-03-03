from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from crypto_news_mcp.server import get_capabilities, get_posts, mcp


class _FakeClient:
    def get_posts(self, **_: object) -> dict[str, object]:
        return {
            "count": 2,
            "next": "https://example.com/page/2",
            "previous": None,
            "results": [
                {
                    "id": 11,
                    "title": "BTC rebounds above key level",
                    "url": "https://example.com/news/11",
                    "published_at": "2026-03-03T08:00:00Z",
                    "currencies": [{"code": "btc"}, {"code": "eth"}],
                    "votes": {"positive": 10, "negative": 2, "important": 1},
                    "source": {"domain": "example.com"},
                },
                {
                    "id": 12,
                    "title": "ETH staking demand grows",
                    "url": "https://example.com/news/12",
                    "published_at": "2026-03-03T08:05:00Z",
                    "currencies": [{"code": "eth"}],
                    "votes": {"positive": 6, "negative": 1, "important": 0},
                    "source": {"domain": "example.com"},
                },
            ],
        }


class ServerToolTests(unittest.TestCase):
    @patch("crypto_news_mcp.server._client", return_value=_FakeClient())
    def test_get_posts_returns_structured_payload(self, _: object) -> None:
        result = get_posts(currencies=["btc", "ETH", "btc"], news_filter="hot", limit=1)
        self.assertEqual(result.query.currencies, ["BTC", "ETH"])
        self.assertEqual(result.query.news_filter, "hot")
        self.assertEqual(result.summary.returned_count, 1)
        self.assertTrue(result.summary.has_next_page)
        self.assertEqual(len(result.items), 1)
        self.assertEqual(result.items[0].currencies, ["BTC", "ETH"])
        self.assertEqual(result.raw_page["count"], 2)

    def test_get_posts_invalid_filter_raises_tool_error(self) -> None:
        with self.assertRaises(RuntimeError) as cm:
            get_posts(news_filter="breaking")
        self.assertIn("[INVALID_PARAMS]", str(cm.exception))

    def test_get_capabilities(self) -> None:
        capabilities = get_capabilities()
        self.assertEqual(capabilities.tool_name, "get_posts")
        self.assertIn("hot", capabilities.supported_filters)
        self.assertTrue(capabilities.readonly)

    def test_list_tools_schema(self) -> None:
        async def _list_tools():
            return await mcp.list_tools()

        tools = asyncio.run(_list_tools())
        tool_map = {tool.name: tool for tool in tools}
        self.assertEqual(sorted(tool_map.keys()), ["get_capabilities", "get_posts"])
        get_posts_schema = tool_map["get_posts"].inputSchema
        properties = get_posts_schema["properties"]
        self.assertEqual(sorted(properties.keys()), ["currencies", "limit", "news_filter"])
        filter_schema = properties["news_filter"]["anyOf"][0]
        self.assertEqual(
            filter_schema["enum"],
            ["rising", "hot", "bullish", "bearish", "important", "saved", "lol"],
        )
        self.assertEqual(properties["limit"]["minimum"], 1)
        self.assertEqual(properties["limit"]["maximum"], 50)


if __name__ == "__main__":
    unittest.main()
