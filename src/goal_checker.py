from __future__ import annotations

from typing import Any


def evaluate_goal(
    goal_name: str,
    goal_amount: float,
    deadline_months: int,
    current_surplus: float,
    current_savings: float,
) -> dict[str, Any]:
    if goal_amount <= 0 or deadline_months <= 0:
        return {
            "goal_name": goal_name,
            "goal_amount": goal_amount,
            "deadline_months": deadline_months,
            "required_monthly_saving": 0.0,
            "status": "not_provided",
            "gap_amount": 0.0,
            "suggested_deadline_months": 0,
            "progress_ratio": 0.0,
        }

    required_monthly = goal_amount / deadline_months
    available = max(0.0, current_surplus)
    progress_ratio = min(1.0, max(0.0, current_savings / goal_amount))

    if required_monthly <= available * 0.7:
        status = "feasible"
    elif required_monthly <= available:
        status = "tight"
    else:
        status = "not_feasible"

    gap_amount = max(0.0, required_monthly - available)
    suggested_deadline = 0
    if available > 0 and status == "not_feasible":
        suggested_deadline = int(-(-goal_amount // available))

    return {
        "goal_name": goal_name,
        "goal_amount": goal_amount,
        "deadline_months": deadline_months,
        "required_monthly_saving": required_monthly,
        "status": status,
        "gap_amount": gap_amount,
        "suggested_deadline_months": suggested_deadline,
        "progress_ratio": round(progress_ratio, 3),
    }
