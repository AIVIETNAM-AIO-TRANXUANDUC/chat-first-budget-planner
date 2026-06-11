from src.conversation_state import missing_required_keys


def test_missing_required_keys():
    missing = missing_required_keys({"monthly_income": 10_000_000})

    assert missing == ["fixed_expenses", "variable_expenses", "current_savings"]
