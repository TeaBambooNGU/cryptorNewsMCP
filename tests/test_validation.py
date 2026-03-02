from __future__ import annotations

import unittest

from crypto_news_mcp.errors import CryptoNewsError
from crypto_news_mcp.validation import (
    normalize_currencies,
    validate_horizon,
    validate_kind,
    validate_limit,
    validate_lookback_hours,
    validate_region,
    validate_top_k,
)


class ValidationTests(unittest.TestCase):
    def test_normalize_currencies(self) -> None:
        self.assertEqual(normalize_currencies([" btc ", "ETH"]), "BTC,ETH")

    def test_validate_kind_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_kind("opinion")

    def test_validate_region_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_region("cn")

    def test_validate_limit_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_limit(100)

    def test_validate_lookback_hours_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_lookback_hours(0)

    def test_validate_top_k_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_top_k(99)

    def test_validate_horizon_invalid(self) -> None:
        with self.assertRaises(CryptoNewsError):
            validate_horizon("weekly")


if __name__ == "__main__":
    unittest.main()
