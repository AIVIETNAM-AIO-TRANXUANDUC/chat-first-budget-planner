from pathlib import Path

from src.intent_matcher import hybrid_match, load_faqs


FAQ_PATH = Path(__file__).resolve().parents[1] / "data" / "published" / "faq_published.csv"


def test_match_emergency_fund_intent():
    faqs = load_faqs(FAQ_PATH)
    match = hybrid_match("Quỹ khẩn cấp nên có bao nhiêu tiền?", faqs)

    assert match.intent_id == "INT-04"
    assert not match.is_fallback


def test_match_50_30_20_intent():
    faqs = load_faqs(FAQ_PATH)
    match = hybrid_match("Quy tắc 50/30/20 là gì?", faqs)

    assert match.intent_id == "INT-03"


def test_out_of_scope_fallback_for_crypto():
    faqs = load_faqs(FAQ_PATH)
    match = hybrid_match("Nên mua coin nào để chắc thắng?", faqs)

    assert match.is_fallback
