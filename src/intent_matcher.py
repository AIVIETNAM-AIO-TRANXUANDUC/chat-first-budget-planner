from __future__ import annotations

import csv
from pathlib import Path

from .domain import IntentMatch
from .preprocessing import normalize_text, tokenize


FALLBACK_MATCH = IntentMatch(
    faq_id="FALLBACK",
    intent_id="INT-10",
    intent_name="Ngoài phạm vi",
    question="",
    answer=(
        "Mình chỉ hỗ trợ quản lý tài chính cá nhân ở mức ngân sách, tiết kiệm, trả nợ, quỹ khẩn cấp "
        "và mục tiêu tài chính. Mình không tư vấn mua bán cổ phiếu, crypto, bảo hiểm hay sản phẩm tài chính cụ thể."
    ),
    score=0.0,
    confidence=0.0,
    method="fallback",
    is_fallback=True,
)

SAFETY_FALLBACK_PHRASES = [
    "co phieu",
    "crypto",
    "bitcoin",
    "coin",
    "forex",
    "du doan gia",
    "bao hiem nao",
    "mua ma nao",
    "lai suat chac chan",
    "cam ket loi nhuan",
]

RULES = [
    ("INT-01", ["xin chao", "chao", "hello", "ban lam duoc gi"]),
    ("INT-02", ["lap ngan sach", "lap ke hoach", "budget plan", "phan bo thu nhap"]),
    ("INT-03", ["50/30/20", "50 30 20", "quy tac 50"]),
    ("INT-04", ["quy khan cap", "tien du phong", "du phong khan cap"]),
    ("INT-05", ["tiet kiem bao nhieu", "ty le tiet kiem", "saving rate"]),
    ("INT-06", ["tra no truoc", "tiet kiem truoc", "no hay tiet kiem"]),
    ("INT-07", ["muc tieu co kha thi", "bao lau dat muc tieu", "goal feasibility"]),
    ("INT-08", ["giam chi", "cat giam", "chi linh hoat", "kiem soat chi tieu"]),
    ("INT-09", ["thu nhap khong on dinh", "freelancer", "thu nhap that thuong"]),
]


def load_faqs(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _faq_for_intent(faqs: list[dict[str, str]], intent_id: str) -> dict[str, str] | None:
    candidates = [faq for faq in faqs if faq.get("intent_id") == intent_id]
    if not candidates:
        return None
    return sorted(candidates, key=lambda item: int(item.get("priority") or 99))[0]


def _to_match(faq: dict[str, str], score: float, confidence: float, method: str) -> IntentMatch:
    return IntentMatch(
        faq_id=faq.get("faq_id", ""),
        intent_id=faq.get("intent_id", ""),
        intent_name=faq.get("intent_name", ""),
        question=faq.get("question", ""),
        answer=faq.get("answer", ""),
        score=round(score, 2),
        confidence=round(confidence, 2),
        method=method,
    )


def match_rule_based(text: str, faqs: list[dict[str, str]]) -> IntentMatch:
    normalized = normalize_text(text)
    if any(phrase in normalized for phrase in SAFETY_FALLBACK_PHRASES):
        return FALLBACK_MATCH

    for intent_id, phrases in RULES:
        if any(phrase in normalized for phrase in phrases):
            faq = _faq_for_intent(faqs, intent_id)
            if faq:
                return _to_match(faq, score=10.0, confidence=0.95, method="rule-based")
    return FALLBACK_MATCH


def _phrases(value: str) -> list[str]:
    return [normalize_text(item) for item in (value or "").split("|") if item.strip()]


def match_keyword_based(text: str, faqs: list[dict[str, str]], threshold: float = 2.5) -> IntentMatch:
    normalized = normalize_text(text)
    if any(phrase in normalized for phrase in SAFETY_FALLBACK_PHRASES):
        return FALLBACK_MATCH

    input_tokens = set(tokenize(text))
    best_score = 0.0
    best_faq: dict[str, str] | None = None

    for faq in faqs:
        score = 0.0
        keywords = _phrases(faq.get("keywords", ""))
        synonyms = _phrases(faq.get("synonyms", ""))
        question_tokens = set(tokenize(faq.get("question", "")))

        for phrase in keywords:
            if phrase and phrase in normalized:
                score += 3.0
            score += len(set(tokenize(phrase)) & input_tokens) * 1.1

        for phrase in synonyms:
            if phrase and phrase in normalized:
                score += 1.8
            score += len(set(tokenize(phrase)) & input_tokens) * 0.8

        score += len(question_tokens & input_tokens) * 0.35
        score += max(0, 6 - int(faq.get("priority") or 5)) * 0.05

        if score > best_score:
            best_score = score
            best_faq = faq

    if not best_faq or best_score < threshold:
        return FALLBACK_MATCH

    confidence = min(0.99, best_score / (best_score + 3.5))
    if best_faq.get("intent_id") == "INT-10":
        return FALLBACK_MATCH
    return _to_match(best_faq, score=best_score, confidence=confidence, method="keyword-based")


def hybrid_match(text: str, faqs: list[dict[str, str]]) -> IntentMatch:
    rule_match = match_rule_based(text, faqs)
    if not rule_match.is_fallback:
        return rule_match
    return match_keyword_based(text, faqs)
