from src.input_parser import extract_budget_profile, parse_what_if


def test_extract_budget_profile_from_vietnamese_sentence():
    profile = extract_budget_profile(
        "Thu nhập 20 triệu, chi phí cố định 7 triệu, chi phí linh hoạt 5 triệu, "
        "tiết kiệm hiện có 30 triệu, muốn mua laptop 25 triệu trong 10 tháng."
    )

    assert profile["monthly_income"] == 20_000_000
    assert profile["fixed_expenses"] == 7_000_000
    assert profile["variable_expenses"] == 5_000_000
    assert profile["current_savings"] == 30_000_000
    assert profile["goal_amount"] == 25_000_000
    assert profile["goal_deadline_months"] == 10


def test_parse_what_if_variable_expense_down():
    result = parse_what_if("Nếu tôi giảm chi linh hoạt 1 triệu thì sao?")

    assert result == {"field": "variable_expenses", "delta": -1_000_000}


def test_parse_what_if_income_up():
    result = parse_what_if("Nếu tôi tăng thu nhập 2 triệu thì sao?")

    assert result == {"field": "monthly_income", "delta": 2_000_000}
