from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.budget_engine import create_budget_plan
from src.conversation_state import init_state, reset_state
from src.domain import profile_from_mapping
from src.input_parser import extract_budget_profile, looks_like_budget_data, merge_profile, parse_what_if
from src.intent_matcher import FALLBACK_MATCH, hybrid_match, load_faqs
from src.preprocessing import format_vnd, normalize_text
from src.query_logger import append_query_log
from src.response_generator import (
    budget_plan_to_markdown,
    faq_match_to_markdown,
    validation_to_message,
    what_if_to_markdown,
)
from src.validators import validate_profile


ROOT_DIR = Path(__file__).resolve().parent
FAQ_PATH = ROOT_DIR / "data" / "published" / "faq_published.csv"
TEST_PATH = ROOT_DIR / "data" / "splits" / "final_test_questions.csv"
LOG_PATH = ROOT_DIR / "logs" / "query_logs.csv"


st.set_page_config(
    page_title="Chatbox Budget Planner",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="collapsed",
)


CUSTOM_CSS = """
<style>
    .main .block-container {
        max-width: 1080px;
        padding-top: 1.2rem;
        padding-bottom: 2rem;
    }
    h1, h2, h3 {
        letter-spacing: 0;
    }
    .app-subtitle {
        color: #52616b;
        margin-top: -0.4rem;
        margin-bottom: 1rem;
        font-size: 0.98rem;
    }
    .visual-panel {
        border: 1px solid #d8dee6;
        border-radius: 8px;
        padding: 1rem;
        background: #fbfcfd;
        color: #111827;
        margin-top: 1rem;
    }
    div[data-testid="stMetric"] {
        border: 1px solid #d8dee6;
        border-radius: 8px;
        padding: 0.8rem 0.9rem;
        background: #ffffff;
    }
    div[data-testid="stMetric"] * {
        color: #111827 !important;
    }
    div[data-testid="stChatInput"] textarea,
    div[data-testid="stChatInput"] input,
    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input {
        color: #111827 !important;
        background: #ffffff !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder,
    div[data-testid="stChatInput"] input::placeholder,
    div[data-testid="stTextInput"] input::placeholder {
        color: #64748b !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatMessage"] {
        border-radius: 8px;
    }
    .stButton button {
        border-radius: 8px;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


@st.cache_data
def get_faqs() -> list[dict[str, str]]:
    return load_faqs(FAQ_PATH)


@st.cache_data
def get_test_dataframe() -> pd.DataFrame:
    return pd.read_csv(TEST_PATH)


def log_interaction(
    user_input: str,
    parsed_fields: dict,
    method: str,
    confidence: float,
    output_type: str,
    output: str,
) -> None:
    append_query_log(
        LOG_PATH,
        session_id=st.session_state.session_id,
        user_input=user_input,
        parsed_fields=parsed_fields,
        method=method,
        confidence=confidence,
        output_type=output_type,
        output_preview=output,
    )


def save_plan(profile: dict, strategy: str) -> str:
    plan = create_budget_plan(profile, strategy=strategy)
    markdown = budget_plan_to_markdown(plan)
    st.session_state.profile = plan.profile
    st.session_state.last_plan = plan
    st.session_state.last_plan_markdown = markdown
    return markdown


def text_message(content: str) -> dict:
    return {"role": "assistant", "content": content, "type": "text"}


def plan_message(content: str, plan) -> dict:
    return {"role": "assistant", "content": content, "type": "plan", "plan": plan, "markdown": content}


def process_chat(prompt: str, faqs: list[dict[str, str]]) -> dict:
    prompt = prompt.strip()
    if not prompt:
        return text_message("Bạn hãy nhập câu hỏi hoặc thông tin tài chính trước khi gửi.")

    normalized = normalize_text(prompt)
    wants_plan_flow = any(term in normalized for term in ["lap ke hoach", "lap ngan sach", "tao plan"])
    is_definition_question = any(term in normalized for term in ["la gi", "nghia la gi", "la sao"])
    if wants_plan_flow and not is_definition_question and not looks_like_budget_data(prompt):
        st.session_state.mode = "planning"
        return text_message("Mình sẽ lấy một số thông tin cơ bản. Bạn có thể nhập vào form ngay trong khung chat bên dưới.")

    what_if = parse_what_if(prompt)
    if what_if and st.session_state.last_plan:
        old_plan = st.session_state.last_plan
        scenario_profile = dict(old_plan.profile)
        field = what_if["field"]
        scenario_profile[field] = max(0.0, float(scenario_profile.get(field, 0) or 0) + what_if["delta"])
        new_plan = create_budget_plan(scenario_profile, strategy=st.session_state.strategy)
        markdown = what_if_to_markdown(old_plan, new_plan, field_label=field)
        st.session_state.profile = new_plan.profile
        st.session_state.last_plan = new_plan
        st.session_state.last_plan_markdown = budget_plan_to_markdown(new_plan)
        log_interaction(prompt, {"what_if": what_if}, "what-if", 1.0, "budget_plan", markdown)
        return plan_message(markdown, new_plan)

    parsed = extract_budget_profile(prompt)
    if parsed or looks_like_budget_data(prompt):
        candidate = merge_profile(st.session_state.profile, parsed)
        st.session_state.profile = candidate
        validation = validate_profile(candidate)
        if validation.is_valid:
            markdown = save_plan(candidate, st.session_state.strategy)
            st.session_state.mode = "idle"
            log_interaction(prompt, parsed, "budget-engine", 1.0, "budget_plan", markdown)
            return plan_message(markdown, st.session_state.last_plan)

        st.session_state.mode = "planning"
        message = validation_to_message(validation)
        log_interaction(prompt, parsed, "validator", 0.0, "clarification", message)
        return text_message(message)

    match = hybrid_match(prompt, faqs)
    if match == FALLBACK_MATCH or match.is_fallback:
        log_interaction(prompt, {}, "fallback", 0.0, "fallback", match.answer)
        return text_message(match.answer)

    response = faq_match_to_markdown(match.answer, match.intent_id, match.method, match.confidence)
    log_interaction(prompt, {}, match.method, match.confidence, "faq_answer", response)
    return text_message(response)


def render_quick_actions() -> None:
    if st.session_state.mode != "idle":
        return

    col_plan, col_faq, _ = st.columns([1.2, 1.2, 3])
    with col_plan:
        if st.button("Lập kế hoạch ngân sách", use_container_width=True):
            st.session_state.mode = "planning"
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "Mình cần một số thông tin cơ bản. Bạn có thể nhập vào form ngay trong khung chat.",
                }
            )
            st.rerun()
    with col_faq:
        if st.button("Hỏi kiến thức tài chính", use_container_width=True):
            st.session_state.mode = "faq"
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "Bạn có thể hỏi về 50/30/20, quỹ khẩn cấp, tiết kiệm, trả nợ hoặc mục tiêu tài chính.",
                }
            )
            st.rerun()


def render_budget_form() -> None:
    profile = st.session_state.profile or {}
    with st.chat_message("assistant"):
        st.markdown("Nhập các thông tin dưới đây để mình tạo kế hoạch ngân sách.")
        with st.form("chat_budget_form", clear_on_submit=False):
            c1, c2 = st.columns(2)
            monthly_income = c1.number_input(
                "Thu nhập hàng tháng",
                min_value=0,
                step=500_000,
                value=int(profile.get("monthly_income") or 20_000_000),
            )
            fixed_expenses = c2.number_input(
                "Chi phí cố định",
                min_value=0,
                step=500_000,
                value=int(profile.get("fixed_expenses") or 7_000_000),
            )
            variable_expenses = c1.number_input(
                "Chi phí linh hoạt",
                min_value=0,
                step=500_000,
                value=int(profile.get("variable_expenses") or 5_000_000),
            )
            current_savings = c2.number_input(
                "Tiết kiệm hiện có",
                min_value=0,
                step=500_000,
                value=int(profile.get("current_savings") or 30_000_000),
            )
            debt_payment = c1.number_input(
                "Trả nợ mỗi tháng",
                min_value=0,
                step=500_000,
                value=int(profile.get("debt_payment") or 0),
            )
            debt_outstanding = c2.number_input(
                "Tổng nợ còn lại",
                min_value=0,
                step=500_000,
                value=int(profile.get("debt_outstanding") or 0),
            )
            financial_goal = st.text_input(
                "Mục tiêu tài chính",
                value=str(profile.get("financial_goal") or "mua laptop"),
            )
            goal_amount = c1.number_input(
                "Số tiền mục tiêu",
                min_value=0,
                step=500_000,
                value=int(profile.get("goal_amount") or 25_000_000),
            )
            goal_deadline_months = c2.number_input(
                "Deadline theo tháng",
                min_value=0,
                max_value=240,
                step=1,
                value=int(profile.get("goal_deadline_months") or 10),
            )
            income_stability = st.selectbox(
                "Độ ổn định thu nhập",
                options=["stable", "unstable", "seasonal"],
                format_func=lambda item: {
                    "stable": "Ổn định",
                    "unstable": "Không ổn định",
                    "seasonal": "Theo mùa",
                }[item],
                index=["stable", "unstable", "seasonal"].index(profile.get("income_stability", "stable")),
            )
            strategy_label = st.radio(
                "Chiến lược",
                options=["Custom priority plan", "50/30/20"],
                horizontal=True,
            )
            submitted = st.form_submit_button("Tạo kế hoạch", use_container_width=True)

        if submitted:
            st.session_state.strategy = "50_30_20" if strategy_label == "50/30/20" else "custom"
            profile_from_form = profile_from_mapping(
                {
                    "monthly_income": monthly_income,
                    "fixed_expenses": fixed_expenses,
                    "variable_expenses": variable_expenses,
                    "current_savings": current_savings,
                    "debt_payment": debt_payment,
                    "debt_outstanding": debt_outstanding,
                    "financial_goal": financial_goal,
                    "goal_amount": goal_amount,
                    "goal_deadline_months": goal_deadline_months,
                    "income_stability": income_stability,
                }
            )
            validation = validate_profile(profile_from_form)
            st.session_state.messages.append({"role": "user", "content": "Đã gửi thông tin tài chính qua form trong chat."})
            if validation.is_valid:
                markdown = save_plan(profile_from_form, st.session_state.strategy)
                st.session_state.messages.append(plan_message(markdown, st.session_state.last_plan))
                log_interaction(
                    "form_submit",
                    profile_from_form,
                    "budget-engine",
                    1.0,
                    "budget_plan",
                    markdown,
                )
                st.session_state.mode = "idle"
            else:
                message = validation_to_message(validation)
                st.session_state.messages.append(text_message(message))
                st.session_state.mode = "planning"
            st.rerun()


def render_plan_visuals(plan, markdown: str, key_suffix: str) -> None:
    if not plan:
        return

    st.markdown('<div class="visual-panel">', unsafe_allow_html=True)
    st.subheader("Kết quả trực quan")
    summary = plan.financial_summary
    metrics = plan.financial_metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Thu nhập", format_vnd(summary["monthly_income"]))
    c2.metric("Tổng chi", format_vnd(summary["total_expenses"]))
    c3.metric("Dòng tiền dư", format_vnd(summary["current_surplus"]))
    c4.metric("Tỷ lệ tiết kiệm", f"{metrics['saving_rate'] * 100:.1f}%")

    allocation_df = pd.DataFrame(plan.visualization_data["allocation"])
    if not allocation_df.empty:
        fig = px.bar(
            allocation_df,
            x="category",
            y="amount",
            color="category",
            text="amount",
            color_discrete_sequence=["#2563eb", "#0f766e", "#d97706", "#7c3aed", "#dc2626", "#475569"],
        )
        fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
        fig.update_layout(
            height=380,
            showlegend=False,
            margin=dict(l=10, r=10, t=25, b=10),
            yaxis_title="VND",
            xaxis_title="",
        )
        st.plotly_chart(fig, use_container_width=True)

    goal_progress = plan.visualization_data["goal_progress"]
    if goal_progress["goal_amount"] > 0:
        progress_percent = min(100, int(goal_progress["progress_ratio"] * 100))
        st.progress(
            progress_percent,
            text=f"Tiến độ mục tiêu {goal_progress['goal_name']}: {progress_percent}%",
        )

    st.download_button(
        "Tải plan Markdown",
        data=markdown,
        file_name="budget_plan.md",
        mime="text/markdown",
        use_container_width=True,
        key=f"download_plan_{key_suffix}",
    )
    st.markdown("</div>", unsafe_allow_html=True)


init_state(st.session_state)
faqs = get_faqs()

with st.sidebar:
    st.header("Phiên demo")
    st.write(f"Session ID: `{st.session_state.session_id}`")
    st.write(f"Mode: `{st.session_state.mode}`")
    st.write(f"FAQ: `{len(faqs)}` câu")
    if st.session_state.profile:
        st.caption("Thông tin đã thu thập")
        st.json(st.session_state.profile, expanded=False)
    if st.button("Reset phiên", use_container_width=True):
        reset_state(st.session_state)
        st.rerun()

st.title("Chatbox Budget Planner")
st.markdown(
    '<div class="app-subtitle">Chatbot tiếng Việt hỗ trợ FAQ tài chính cá nhân, lập ngân sách rule-based và kiểm tra mục tiêu.</div>',
    unsafe_allow_html=True,
)

for index, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("type") == "plan":
            render_plan_visuals(
                message.get("plan"),
                message.get("markdown", message["content"]),
                key_suffix=str(index),
            )

render_quick_actions()

if st.session_state.mode == "planning":
    render_budget_form()

with st.expander("Test cases seed", expanded=False):
    st.dataframe(get_test_dataframe(), use_container_width=True, hide_index=True)

prompt = st.chat_input("Nhập câu hỏi, dữ liệu tài chính hoặc kịch bản what-if")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    answer_message = process_chat(prompt, faqs)
    st.session_state.messages.append(answer_message)
    st.rerun()
