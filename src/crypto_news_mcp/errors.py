from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CryptoNewsError(Exception):
    code: str
    message: str
    status_code: int | None = None

    def __str__(self) -> str:
        if self.status_code is None:
            return f"{self.code}: {self.message}"
        return f"{self.code}({self.status_code}): {self.message}"
