from __future__ import annotations

from .domain import BudgetPlan, ValidationResult
from .preprocessing import format_vnd, percent


GOAL_STATUS_LABELS = {
    "not_provided": "Chưa nhập mục tiêu",
    "feasible": "Khả thi",
    "tight": "Căng nhưng có thể thử",
    "not_feasible": "Chưa khả thi",
}


def budget_plan_to_markdown(plan: BudgetPlan) -> str:
    summary = plan.financial_summary
    metrics = plan.financial_metrics
    goal = plan.goal_feasibility
    lines = [
        "### Kế hoạch ngân sách đề xuất",
        "",
        "**Tóm tắt tài chính**",
        f"- Thu nhập hàng tháng: **{format_vnd(summary['monthly_income'])}**",
        f"- Tổng chi hiện tại: **{format_vnd(summary['total_expenses'])}**",
        f"- Dòng tiền hiện tại: **{format_vnd(summary['current_surplus'])}**",
        f"- Tỷ lệ tiết kiệm hiện tại: **{percent(summary['current_surplus'], summary['monthly_income'])}%**",
        "",
        "**Chỉ số chính**",
        f"- Tỷ lệ chi tiêu: **{metrics['expense_ratio'] * 100:.1f}%**",
        f"- Quỹ khẩn cấp hiện đủ khoảng **{metrics['emergency_months']:.1f} tháng**",
        f"- Tỷ lệ trả nợ/thu nhập: **{metrics['debt_ratio'] * 100:.1f}%**",
        "",
        "**Phân bổ đề xuất**",
    ]

    income = summary["monthly_income"]
    for name, amount in plan.budget_allocation.items():
        lines.append(f"- {name}: **{format_vnd(amount)}** ({percent(amount, income)}%)")

    if goal.get("status") != "not_provided":
        lines.extend(
            [
                "",
                "**Đánh giá mục tiêu**",
                f"- Mục tiêu: {goal.get('goal_name') or 'mục tiêu tài chính'}",
                f"- Cần tiết kiệm mỗi tháng: **{format_vnd(goal['required_monthly_saving'])}**",
                f"- Trạng thái: **{GOAL_STATUS_LABELS.get(goal['status'], goal['status'])}**",
            ]
        )
        if goal.get("suggested_deadline_months"):
            lines.append(f"- Deadline gợi ý thực tế hơn: khoảng **{goal['suggested_deadline_months']} tháng**")

    if plan.warnings:
        lines.extend(["", "**Cảnh báo**"])
        lines.extend(f"- {warning}" for warning in plan.warnings)

    lines.extend(["", "**Hành động ưu tiên tháng này**"])
    lines.extend(f"{index}. {action}" for index, action in enumerate(plan.action_items, start=1))

    lines.extend(["", "**Giải thích logic**"])
    lines.extend(f"- {item}" for item in plan.explanation)
    return "\n".join(lines)


def validation_to_message(result: ValidationResult) -> str:
    lines: list[str] = []
    if result.missing_fields:
        lines.append("Mình cần thêm các thông tin sau trước khi lập plan:")
        lines.extend(f"- {field}" for field in result.missing_fields)
    if result.errors:
        lines.append("Có dữ liệu cần sửa:")
        lines.extend(f"- {error}" for error in result.errors)
    if result.warnings:
        lines.append("Lưu ý:")
        lines.extend(f"- {warning}" for warning in result.warnings)
    lines.append(
        "Bạn có thể nhập nhanh trong form hoặc gõ: `Thu nhập 20 triệu, chi cố định 7 triệu, "
        "chi linh hoạt 5 triệu, tiết kiệm hiện có 30 triệu.`"
    )
    return "\n".join(lines)


def faq_match_to_markdown(answer: str, intent_id: str, method: str, confidence: float) -> str:
    return answer


def what_if_to_markdown(old_plan: BudgetPlan, new_plan: BudgetPlan, field_label: str) -> str:
    old_surplus = old_plan.financial_summary["current_surplus"]
    new_surplus = new_plan.financial_summary["current_surplus"]
    delta = new_surplus - old_surplus
    return (
        f"### Kịch bản what-if: {field_label}\n\n"
        f"- Dòng tiền cũ: **{format_vnd(old_surplus)}**\n"
        f"- Dòng tiền mới: **{format_vnd(new_surplus)}**\n"
        f"- Chênh lệch: **{format_vnd(delta)}**\n\n"
        + budget_plan_to_markdown(new_plan)
    )
