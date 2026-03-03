from __future__ import annotations

import unittest

from crypto_news_mcp.errors import CryptoNewsError
from crypto_news_mcp.validation import normalize_currencies, validate_filter, validate_kind, validate_region


class ValidationTests(unittest.TestCase):
    def test_normalize_currencies(self) -> None:
        self.assertEqual(normalize_currencies([" btc ", "ETH"]), "BTC,ETH")

    def test_normalize_currencies_dedup(self) -> None:
        self.assertEqual(normalize_currencies(["btc", "BTC", " eth "]), "BTC,ETH")

    def test_normalize_currencies_invalid_symbol(self) -> None:
        with self.assertRaises(CryptoNewsError):
            normalize_currencies(["btc*", "ETH"])

    def test_normalize_currencies_too_many(self) -> None:
        currencies = [f"c{i}" for i in range(21)]
        with self.assertRaises(CryptoNewsError):
            normalize_currencies(currencies)

    def test_validate_kind_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_kind("opinion")

    def test_validate_filter_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_filter("breaking")

    def test_validate_region_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_region("cn")


if __name__ == "__main__":
    unittest.main()
