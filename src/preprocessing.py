from __future__ import annotations

import re
import unicodedata


def normalize_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = text.replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    text = re.sub(r"[^a-z0-9/%., ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> list[str]:
    normalized = normalize_text(text)
    return [token for token in re.split(r"[^a-z0-9]+", normalized) if len(token) >= 2]


def format_vnd(value: float | int | None) -> str:
    value = float(value or 0)
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value):,.0f} VND"


def percent(value: float | int | None, base: float | int | None) -> float:
    base = float(base or 0)
    if base <= 0:
        return 0.0
    return round(float(value or 0) / base * 100, 1)
