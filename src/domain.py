from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


REQUIRED_FIELDS = (
    "monthly_income",
    "fixed_expenses",
    "variable_expenses",
    "current_savings",
)

MONEY_FIELDS = (
    "monthly_income",
    "fixed_expenses",
    "variable_expenses",
    "current_savings",
    "debt_payment",
    "debt_outstanding",
    "goal_amount",
)


@dataclass
class ValidationResult:
    is_valid: bool
    missing_fields: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class IntentMatch:
    faq_id: str
    intent_id: str
    intent_name: str
    question: str
    answer: str
    score: float
    confidence: float
    method: str
    is_fallback: bool = False


@dataclass
class BudgetPlan:
    strategy: str
    profile: dict[str, Any]
    financial_summary: dict[str, float]
    financial_metrics: dict[str, float]
    budget_allocation: dict[str, float]
    goal_feasibility: dict[str, Any]
    warnings: list[str]
    action_items: list[str]
    explanation: list[str]
    visualization_data: dict[str, Any]


def profile_from_mapping(data: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize profile keys and numeric defaults used across modules."""
    data = data or {}
    profile: dict[str, Any] = {
        "monthly_income": data.get("monthly_income"),
        "fixed_expenses": data.get("fixed_expenses"),
        "variable_expenses": data.get("variable_expenses"),
        "current_savings": data.get("current_savings"),
        "debt_payment": data.get("debt_payment", 0) or 0,
        "debt_outstanding": data.get("debt_outstanding", 0) or 0,
        "financial_goal": data.get("financial_goal", "") or "",
        "goal_amount": data.get("goal_amount", 0) or 0,
        "goal_deadline_months": data.get("goal_deadline_months", 0) or 0,
        "age": data.get("age", 0) or 0,
        "job": data.get("job", "") or "",
        "city": data.get("city", "") or "",
        "dependents": data.get("dependents", 0) or 0,
        "income_stability": data.get("income_stability", "stable") or "stable",
        "currency": data.get("currency", "VND") or "VND",
    }

    for field_name in MONEY_FIELDS:
        value = profile.get(field_name)
        if value in ("", None):
            continue
        profile[field_name] = float(value)

    for field_name in ("goal_deadline_months", "age", "dependents"):
        value = profile.get(field_name)
        if value in ("", None):
            continue
        profile[field_name] = int(value or 0)

    return profile
