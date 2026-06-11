from __future__ import annotations

import uuid
from typing import Any

from .domain import REQUIRED_FIELDS


FIELD_LABELS = {
    "monthly_income": "thu nhập hàng tháng",
    "fixed_expenses": "chi phí cố định",
    "variable_expenses": "chi phí linh hoạt",
    "current_savings": "tiết kiệm hiện có",
}


def default_messages() -> list[dict[str, str]]:
    return [
        {
            "role": "assistant",
            "content": (
                "Chào bạn. Mình có thể giúp bạn lập kế hoạch ngân sách cá nhân hoặc trả lời câu hỏi "
                "về tài chính cá nhân. Hãy chọn một hướng bắt đầu bên dưới."
            ),
        }
    ]


def init_state(session_state: Any) -> None:
    if "session_id" not in session_state:
        session_state.session_id = str(uuid.uuid4())[:8]
    if "mode" not in session_state:
        session_state.mode = "idle"
    if "messages" not in session_state:
        session_state.messages = default_messages()
    if "profile" not in session_state:
        session_state.profile = {}
    if "last_plan" not in session_state:
        session_state.last_plan = None
    if "last_plan_markdown" not in session_state:
        session_state.last_plan_markdown = ""
    if "strategy" not in session_state:
        session_state.strategy = "custom"


def reset_state(session_state: Any) -> None:
    session_id = str(uuid.uuid4())[:8]
    session_state.clear()
    session_state.session_id = session_id
    session_state.mode = "idle"
    session_state.messages = default_messages()
    session_state.profile = {}
    session_state.last_plan = None
    session_state.last_plan_markdown = ""
    session_state.strategy = "custom"


def missing_required_keys(profile: dict[str, Any]) -> list[str]:
    return [field for field in REQUIRED_FIELDS if profile.get(field) in (None, "")]
