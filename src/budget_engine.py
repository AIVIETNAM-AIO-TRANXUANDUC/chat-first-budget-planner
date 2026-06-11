from __future__ import annotations

from typing import Any

from .domain import BudgetPlan, profile_from_mapping
from .goal_checker import evaluate_goal
from .preprocessing import format_vnd
from .validators import validate_profile


def _safe(value: Any) -> float:
    return float(value or 0)


def create_budget_plan(data: dict[str, Any], strategy: str = "custom") -> BudgetPlan:
    profile = profile_from_mapping(data)
    validation = validate_profile(profile)
    if validation.missing_fields or validation.errors:
        raise ValueError("; ".join(validation.missing_fields + validation.errors))

    income = _safe(profile["monthly_income"])
    fixed = _safe(profile["fixed_expenses"])
    variable = _safe(profile["variable_expenses"])
    savings = _safe(profile["current_savings"])
    debt_payment = _safe(profile.get("debt_payment"))
    debt_outstanding = _safe(profile.get("debt_outstanding"))
    goal_amount = _safe(profile.get("goal_amount"))
    deadline = int(profile.get("goal_deadline_months") or 0)

    current_total_expenses = fixed + variable + debt_payment
    current_surplus = income - current_total_expenses
    basic_monthly_cost = fixed + variable * 0.7 + debt_payment
    target_months = 6 if profile.get("income_stability") != "stable" else 3
    emergency_target = basic_monthly_cost * target_months
    emergency_gap = max(0.0, emergency_target - savings)

    goal_feasibility = evaluate_goal(
        goal_name=profile.get("financial_goal", ""),
        goal_amount=goal_amount,
        deadline_months=deadline,
        current_surplus=current_surplus,
        current_savings=savings,
    )

    if strategy == "50_30_20":
        allocation, rule_warnings, explanation = _plan_50_30_20(
            income=income,
            fixed=fixed,
            variable=variable,
            debt_payment=debt_payment,
        )
    else:
        allocation, rule_warnings, explanation = _plan_custom(
            income=income,
            fixed=fixed,
            variable=variable,
            debt_payment=debt_payment,
            emergency_gap=emergency_gap,
            goal_required=goal_feasibility["required_monthly_saving"],
            current_surplus=current_surplus,
        )

    warnings = _build_warnings(
        validation_warnings=validation.warnings,
        rule_warnings=rule_warnings,
        current_surplus=current_surplus,
        emergency_gap=emergency_gap,
        debt_payment=debt_payment,
        debt_outstanding=debt_outstanding,
        income=income,
        goal_feasibility=goal_feasibility,
    )

    recommended_total = sum(allocation.values())
    financial_summary = {
        "monthly_income": income,
        "total_expenses": current_total_expenses,
        "current_surplus": current_surplus,
        "recommended_total": recommended_total,
        "recommended_remaining": income - recommended_total,
    }
    financial_metrics = {
        "saving_rate": current_surplus / income if income > 0 else 0.0,
        "expense_ratio": (fixed + variable) / income if income > 0 else 0.0,
        "emergency_months": savings / basic_monthly_cost if basic_monthly_cost > 0 else 0.0,
        "debt_ratio": debt_payment / income if income > 0 else 0.0,
        "emergency_target": emergency_target,
        "emergency_gap": emergency_gap,
        "target_emergency_months": float(target_months),
    }

    action_items = _build_action_items(
        current_surplus=current_surplus,
        variable=variable,
        allocation=allocation,
        emergency_gap=emergency_gap,
        goal_feasibility=goal_feasibility,
        debt_payment=debt_payment,
    )

    visualization_data = {
        "allocation": [
            {"category": category, "amount": amount}
            for category, amount in allocation.items()
            if amount > 0
        ],
        "goal_progress": {
            "goal_name": goal_feasibility.get("goal_name") or "Mục tiêu tài chính",
            "goal_amount": goal_amount,
            "current_savings": min(savings, goal_amount) if goal_amount > 0 else 0.0,
            "progress_ratio": goal_feasibility.get("progress_ratio", 0.0),
        },
    }

    return BudgetPlan(
        strategy=strategy,
        profile=profile,
        financial_summary=financial_summary,
        financial_metrics=financial_metrics,
        budget_allocation=allocation,
        goal_feasibility=goal_feasibility,
        warnings=warnings,
        action_items=action_items,
        explanation=explanation,
        visualization_data=visualization_data,
    )


def _plan_50_30_20(
    income: float,
    fixed: float,
    variable: float,
    debt_payment: float,
) -> tuple[dict[str, float], list[str], list[str]]:
    needs_cap = income * 0.5
    wants_cap = income * 0.3
    savings_cap = income * 0.2
    warnings: list[str] = []

    recommended_variable = min(variable, wants_cap)
    available_after_spending = max(0.0, income - fixed - recommended_variable - debt_payment)
    emergency_fund = min(available_after_spending, savings_cap * 0.5)
    extra_saving = max(0.0, available_after_spending - emergency_fund)

    if fixed > needs_cap:
        warnings.append(f"Chi phí cố định đang cao hơn mốc 50% khoảng {format_vnd(fixed - needs_cap)}.")
    if variable > wants_cap:
        warnings.append(f"Chi linh hoạt nên giảm khoảng {format_vnd(variable - wants_cap)} để gần quy tắc 50/30/20.")
    if debt_payment > savings_cap:
        warnings.append("Khoản trả nợ đang chiếm nhiều hơn phần 20% dành cho tiết kiệm và trả nợ.")

    allocation = {
        "Chi phí thiết yếu": fixed,
        "Chi tiêu linh hoạt": recommended_variable,
        "Trả nợ": debt_payment,
        "Quỹ khẩn cấp": emergency_fund,
        "Tiết kiệm mục tiêu": 0.0,
        "Tiết kiệm thêm": extra_saving,
    }
    explanation = [
        "Quy tắc 50/30/20 dùng 50% thu nhập cho nhu cầu thiết yếu, 30% cho chi linh hoạt và 20% cho tiết kiệm hoặc trả nợ.",
        "Hệ thống vẫn giữ chi phí cố định và trả nợ thực tế, sau đó khuyến nghị điều chỉnh phần chi linh hoạt nếu vượt mốc tham chiếu.",
    ]
    return allocation, warnings, explanation


def _plan_custom(
    income: float,
    fixed: float,
    variable: float,
    debt_payment: float,
    emergency_gap: float,
    goal_required: float,
    current_surplus: float,
) -> tuple[dict[str, float], list[str], list[str]]:
    warnings: list[str] = []
    available_after_fixed_debt = max(0.0, income - fixed - debt_payment)

    emergency_desired = 0.0
    if emergency_gap > 0 and available_after_fixed_debt > 0:
        emergency_desired = min(emergency_gap, max(income * 0.05, available_after_fixed_debt * 0.2))

    priority_need = emergency_desired + max(0.0, goal_required)
    flexible_cap = max(0.0, available_after_fixed_debt - priority_need)
    recommended_variable = min(variable, flexible_cap if priority_need > 0 else variable)

    if current_surplus < 0:
        recommended_variable = max(0.0, variable - abs(current_surplus))
        warnings.append(
            f"Dòng tiền hiện tại âm {format_vnd(abs(current_surplus))}. Ưu tiên đầu tiên là giảm chi linh hoạt hoặc tăng thu nhập."
        )

    if recommended_variable < variable:
        warnings.append(
            f"Nên giảm chi linh hoạt khoảng {format_vnd(variable - recommended_variable)} mỗi tháng để plan khả thi hơn."
        )

    available_extra = max(0.0, income - fixed - debt_payment - recommended_variable)
    emergency_fund = min(emergency_gap, emergency_desired, available_extra) if emergency_gap > 0 else 0.0
    remaining_after_emergency = max(0.0, available_extra - emergency_fund)
    goal_saving = min(max(0.0, goal_required), remaining_after_emergency)
    extra_saving = max(0.0, remaining_after_emergency - goal_saving)

    allocation = {
        "Chi phí thiết yếu": fixed,
        "Chi tiêu linh hoạt": recommended_variable,
        "Trả nợ": debt_payment,
        "Quỹ khẩn cấp": emergency_fund,
        "Tiết kiệm mục tiêu": goal_saving,
        "Tiết kiệm thêm": extra_saving,
    }
    explanation = [
        "Custom plan ưu tiên chi phí thiết yếu và trả nợ trước, sau đó mới phân bổ cho quỹ khẩn cấp, mục tiêu tài chính và chi linh hoạt.",
        "Nếu dòng tiền không đủ, hệ thống khuyến nghị giảm chi linh hoạt vì đây là nhóm dễ điều chỉnh nhất trong ngắn hạn.",
    ]
    return allocation, warnings, explanation


def _build_warnings(
    validation_warnings: list[str],
    rule_warnings: list[str],
    current_surplus: float,
    emergency_gap: float,
    debt_payment: float,
    debt_outstanding: float,
    income: float,
    goal_feasibility: dict[str, Any],
) -> list[str]:
    warnings = list(validation_warnings) + list(rule_warnings)
    if emergency_gap > 0:
        warnings.append(f"Quỹ khẩn cấp còn thiếu khoảng {format_vnd(emergency_gap)} so với mức mục tiêu.")
    if income > 0 and debt_payment / income > 0.3:
        warnings.append("Khoản trả nợ hàng tháng đang vượt 30% thu nhập, cần kiểm soát rủi ro nợ.")
    if debt_outstanding > 0 and debt_payment == 0:
        warnings.append("Bạn có tổng nợ còn lại nhưng chưa nhập khoản trả nợ hàng tháng.")
    if goal_feasibility.get("status") == "not_feasible":
        gap = goal_feasibility.get("gap_amount", 0.0)
        warnings.append(f"Mục tiêu hiện chưa khả thi, còn thiếu khoảng {format_vnd(gap)} mỗi tháng.")
    if current_surplus == 0:
        warnings.append("Dòng tiền dư hiện bằng 0, chưa có khoảng đệm an toàn cho biến động.")
    return list(dict.fromkeys(warnings))


def _build_action_items(
    current_surplus: float,
    variable: float,
    allocation: dict[str, float],
    emergency_gap: float,
    goal_feasibility: dict[str, Any],
    debt_payment: float,
) -> list[str]:
    actions: list[str] = []
    if current_surplus < 0:
        actions.append("Tạm dừng các khoản chi linh hoạt không cần thiết cho đến khi dòng tiền tháng không còn âm.")
    if allocation.get("Chi tiêu linh hoạt", 0) < variable:
        actions.append(f"Đặt trần chi linh hoạt mới ở mức {format_vnd(allocation['Chi tiêu linh hoạt'])}.")
    if emergency_gap > 0 and allocation.get("Quỹ khẩn cấp", 0) > 0:
        actions.append(f"Tự động chuyển {format_vnd(allocation['Quỹ khẩn cấp'])} vào quỹ khẩn cấp khi nhận thu nhập.")
    if goal_feasibility.get("status") in {"feasible", "tight"} and allocation.get("Tiết kiệm mục tiêu", 0) > 0:
        goal_name = goal_feasibility.get("goal_name") or "mục tiêu tài chính"
        actions.append(f"Tách {format_vnd(allocation['Tiết kiệm mục tiêu'])} mỗi tháng cho {goal_name}.")
    if debt_payment > 0:
        actions.append("Duy trì trả nợ đúng hạn trước khi tăng chi tiêu linh hoạt.")
    actions.append("Theo dõi thực chi hàng tuần và cập nhật lại plan nếu thu nhập hoặc chi phí thay đổi.")
    return actions[:5]
