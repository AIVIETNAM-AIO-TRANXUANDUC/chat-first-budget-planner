from __future__ import annotations

from typing import Any

from .domain import REQUIRED_FIELDS, ValidationResult, profile_from_mapping
from .preprocessing import format_vnd


FIELD_LABELS = {
    "monthly_income": "thu nhập hàng tháng",
    "fixed_expenses": "chi phí cố định",
    "variable_expenses": "chi phí linh hoạt",
    "current_savings": "tiết kiệm hiện có",
    "debt_payment": "trả nợ mỗi tháng",
    "debt_outstanding": "tổng nợ còn lại",
    "goal_amount": "số tiền mục tiêu",
    "goal_deadline_months": "deadline mục tiêu",
}


def validate_profile(data: dict[str, Any]) -> ValidationResult:
    profile = profile_from_mapping(data)
    missing: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []

    for field_name in REQUIRED_FIELDS:
        value = profile.get(field_name)
        if value in (None, ""):
            missing.append(FIELD_LABELS[field_name])

    income = float(profile.get("monthly_income") or 0)
    if profile.get("monthly_income") is not None and income <= 0:
        errors.append("Thu nhập hàng tháng phải lớn hơn 0.")

    for field_name in (
        "fixed_expenses",
        "variable_expenses",
        "current_savings",
        "debt_payment",
        "debt_outstanding",
        "goal_amount",
    ):
        value = profile.get(field_name)
        if value not in (None, "") and float(value) < 0:
            errors.append(f"{FIELD_LABELS[field_name].capitalize()} không được âm.")

    deadline = int(profile.get("goal_deadline_months") or 0)
    if deadline < 0:
        errors.append("Deadline mục tiêu không được âm.")

    fixed = float(profile.get("fixed_expenses") or 0)
    variable = float(profile.get("variable_expenses") or 0)
    debt_payment = float(profile.get("debt_payment") or 0)
    if income > 0 and fixed + variable + debt_payment > income:
        deficit = fixed + variable + debt_payment - income
        warnings.append(f"Tổng chi hiện tại vượt thu nhập khoảng {format_vnd(deficit)} mỗi tháng.")

    if profile.get("goal_amount", 0) and not profile.get("goal_deadline_months", 0):
        warnings.append("Bạn đã nhập số tiền mục tiêu nhưng chưa nhập deadline theo tháng.")

    return ValidationResult(
        is_valid=not missing and not errors,
        missing_fields=missing,
        errors=errors,
        warnings=warnings,
    )


def missing_field_keys(data: dict[str, Any]) -> list[str]:
    profile = profile_from_mapping(data)
    return [field_name for field_name in REQUIRED_FIELDS if profile.get(field_name) in (None, "")]


def validation_to_short_message(result: ValidationResult) -> str:
    lines: list[str] = []
    if result.missing_fields:
        lines.append("Mình còn thiếu: " + ", ".join(result.missing_fields) + ".")
    if result.errors:
        lines.extend(result.errors)
    if result.warnings:
        lines.extend(result.warnings)
    return "\n".join(lines)
