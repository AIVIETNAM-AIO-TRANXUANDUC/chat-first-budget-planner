from __future__ import annotations

import re
from typing import Any

from .domain import profile_from_mapping
from .preprocessing import normalize_text


MONEY_RE = re.compile(
    r"(?P<num>\d[\d.,]*)(?:\s*)(?P<unit>ty|ti|trieu|tr|m|nghin|ngan|k|dong|vnd|d)?"
)

FIELD_KEYWORDS = {
    "monthly_income": ["thu nhap", "tong thu", "luong", "income"],
    "fixed_expenses": ["chi phi co dinh", "co dinh", "thue nha", "dien nuoc", "nha o", "fixed"],
    "variable_expenses": [
        "chi phi linh hoat",
        "chi linh hoat",
        "linh hoat",
        "an uong",
        "mua sam",
        "giai tri",
        "chi tieu",
        "variable",
    ],
    "current_savings": ["tiet kiem hien co", "tiet kiem", "hien co", "dang co", "tai san", "von tu co"],
    "debt_payment": ["tra no moi thang", "tra no hang thang", "tra no", "debt payment"],
    "debt_outstanding": ["tong no", "no con lai", "du no", "khoan no", "no"],
    "goal_amount": ["muc tieu", "can", "muon mua", "mua", "goal"],
}


def _parse_number(raw: str, unit: str | None, assume_million: bool = False) -> float:
    cleaned = raw.strip("., ")
    if not cleaned:
        return 0.0

    separators = re.findall(r"[,.]", cleaned)
    if len(separators) == 1:
        left, right = re.split(r"[,.]", cleaned)
        if unit in {"trieu", "tr", "m", "ty", "ti"} and len(right) <= 2:
            value = float(f"{left}.{right}")
        elif len(right) == 3 and len(left) <= 3:
            value = float(left + right)
        else:
            value = float(f"{left}.{right}")
    elif len(separators) > 1:
        value = float(re.sub(r"[,.]", "", cleaned))
    else:
        value = float(cleaned)

    unit = unit or ""
    if unit in {"ty", "ti"}:
        return value * 1_000_000_000
    if unit in {"trieu", "tr", "m"}:
        return value * 1_000_000
    if unit in {"nghin", "ngan", "k"}:
        return value * 1_000
    if unit in {"dong", "vnd", "d"}:
        return value
    if assume_million and 0 < value < 1000:
        return value * 1_000_000
    return value


def _money_mentions(text: str) -> list[dict[str, Any]]:
    mentions: list[dict[str, Any]] = []
    for match in MONEY_RE.finditer(text):
        unit = match.group("unit")
        value = _parse_number(match.group("num"), unit, assume_million=bool(unit))
        mentions.append(
            {
                "start": match.start(),
                "end": match.end(),
                "raw": match.group(0),
                "value": value,
                "unit": unit,
            }
        )
    return mentions


def _extract_field(text: str, keywords: list[str]) -> float | None:
    mentions = _money_mentions(text)
    if not mentions:
        return None

    for keyword in keywords:
        for keyword_match in re.finditer(re.escape(keyword), text):
            key_start, key_end = keyword_match.span()
            after = [
                money
                for money in mentions
                if money["start"] >= key_end and money["start"] - key_end <= 90
            ]
            if after:
                value = after[0]["value"]
                if after[0]["unit"] is None and 0 < value < 1000:
                    value *= 1_000_000
                return value

            before = [
                money
                for money in mentions
                if money["end"] <= key_start and key_start - money["end"] <= 35
            ]
            if before:
                value = before[-1]["value"]
                if before[-1]["unit"] is None and 0 < value < 1000:
                    value *= 1_000_000
                return value
    return None


def _extract_deadline_months(text: str) -> int | None:
    patterns = [
        r"(?:trong|sau)\s+(\d+)\s*(?:thang|month)",
        r"(\d+)\s*(?:thang|month)\s+(?:toi|nua|de|cho)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))
    return None


def _extract_age(text: str) -> int | None:
    match = re.search(r"(\d{2})\s*(?:tuoi)", text)
    if match:
        return int(match.group(1))
    return None


def _extract_dependents(text: str) -> int | None:
    match = re.search(r"(\d+)\s*(?:nguoi phu thuoc|con nho|nguoi an theo)", text)
    if match:
        return int(match.group(1))
    return None


def _extract_goal_text(text: str) -> str:
    patterns = [
        r"(?:muon|du dinh)\s+(?:mua|dat|tiet kiem de)?\s*([a-z0-9 ]{3,45}?)(?:\d|trong|voi|$)",
        r"(?:muc tieu)\s+(?:la|de)?\s*([a-z0-9 ]{3,45}?)(?:\d|trong|voi|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            goal = match.group(1).strip()
            goal = re.sub(r"\b(trieu|tr|m|dong|vnd|thang|can)\b", "", goal).strip()
            if goal:
                return goal
    return ""


def extract_budget_profile(text: str) -> dict[str, Any]:
    normalized = normalize_text(text)
    profile: dict[str, Any] = {}

    for field_name, keywords in FIELD_KEYWORDS.items():
        value = _extract_field(normalized, keywords)
        if value is not None:
            profile[field_name] = value

    deadline = _extract_deadline_months(normalized)
    if deadline:
        profile["goal_deadline_months"] = deadline

    goal_text = _extract_goal_text(normalized)
    if goal_text:
        profile["financial_goal"] = goal_text

    age = _extract_age(normalized)
    if age:
        profile["age"] = age

    dependents = _extract_dependents(normalized)
    if dependents is not None:
        profile["dependents"] = dependents

    if any(term in normalized for term in ["freelancer", "khong on dinh", "that thuong", "theo du an", "mua vu"]):
        profile["income_stability"] = "unstable"

    return profile


def merge_profile(base: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base or {})
    for key, value in updates.items():
        if value not in (None, ""):
            merged[key] = value
    return profile_from_mapping(merged)


def looks_like_budget_data(text: str) -> bool:
    normalized = normalize_text(text)
    money_count = len(_money_mentions(normalized))
    has_budget_keyword = any(
        keyword in normalized
        for keyword in [
            "thu nhap",
            "luong",
            "chi phi",
            "chi tieu",
            "tiet kiem",
            "tra no",
            "muc tieu",
            "ngan sach",
            "lap plan",
        ]
    )
    return money_count >= 2 or (money_count >= 1 and has_budget_keyword)


def parse_what_if(text: str) -> dict[str, Any]:
    normalized = normalize_text(text)
    if not any(term in normalized for term in ["neu", "giam", "tang", "what if"]):
        return {}

    amount = _extract_field(normalized, ["giam", "tang"])
    if amount is None:
        return {}

    field = "variable_expenses"
    if any(term in normalized for term in ["thu nhap", "luong", "tong thu"]):
        field = "monthly_income"
    elif any(term in normalized for term in ["co dinh", "thue nha", "dien nuoc"]):
        field = "fixed_expenses"
    elif any(term in normalized for term in ["tra no", "khoan no", "debt"]):
        field = "debt_payment"

    direction = -1 if "giam" in normalized else 1
    return {"field": field, "delta": direction * amount}
