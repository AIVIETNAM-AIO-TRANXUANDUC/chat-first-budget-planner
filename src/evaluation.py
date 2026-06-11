from __future__ import annotations

from pathlib import Path

import pandas as pd

from .intent_matcher import hybrid_match, load_faqs


def evaluate_faq(test_path: str | Path, faq_path: str | Path) -> dict[str, float]:
    tests = pd.read_csv(test_path)
    faqs = load_faqs(faq_path)
    faq_tests = tests[tests["task"] == "faq"]
    if faq_tests.empty:
        return {"faq_accuracy": 0.0, "total": 0}

    correct = 0
    for _, row in faq_tests.iterrows():
        match = hybrid_match(str(row["user_input"]), faqs)
        if match.intent_id == row["expected_intent"]:
            correct += 1

    return {"faq_accuracy": correct / len(faq_tests), "total": float(len(faq_tests))}


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    result = evaluate_faq(
        root / "data" / "splits" / "final_test_questions.csv",
        root / "data" / "published" / "faq_published.csv",
    )
    print(result)
