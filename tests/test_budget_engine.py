from src.budget_engine import create_budget_plan


def valid_profile():
    return {
        "monthly_income": 20_000_000,
        "fixed_expenses": 7_000_000,
        "variable_expenses": 5_000_000,
        "current_savings": 30_000_000,
        "debt_payment": 1_000_000,
        "financial_goal": "mua laptop",
        "goal_amount": 25_000_000,
        "goal_deadline_months": 10,
    }


def test_create_custom_plan_has_required_sections():
    plan = create_budget_plan(valid_profile(), strategy="custom")

    assert plan.financial_summary["monthly_income"] == 20_000_000
    assert plan.financial_summary["current_surplus"] == 7_000_000
    assert "Quỹ khẩn cấp" in plan.budget_allocation
    assert plan.goal_feasibility["status"] in {"feasible", "tight", "not_feasible"}
    assert plan.action_items


def test_goal_not_feasible_when_required_saving_exceeds_surplus():
    profile = valid_profile()
    profile["goal_amount"] = 200_000_000
    profile["goal_deadline_months"] = 10
    plan = create_budget_plan(profile, strategy="custom")

    assert plan.goal_feasibility["status"] == "not_feasible"
    assert any("Mục tiêu hiện chưa khả thi" in warning for warning in plan.warnings)


def test_50_30_20_strategy_runs():
    plan = create_budget_plan(valid_profile(), strategy="50_30_20")

    assert plan.strategy == "50_30_20"
    assert "Chi tiêu linh hoạt" in plan.budget_allocation
