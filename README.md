# Chatbox Budget Planner

Web chatbot tiếng Việt hỗ trợ FAQ tài chính cá nhân, lập kế hoạch ngân sách rule-based, kiểm tra mục tiêu tài chính và hiển thị kết quả bằng metric cards, allocation chart, goal progress.

## Scope MVP

- Chat-first flow: người dùng bắt đầu từ chatbox.
- Form nhập liệu nằm trong vùng chat sau khi chọn lập kế hoạch ngân sách.
- FAQ dùng intent/rule/keyword matching.
- Budget planner dùng rule-based engine, không dùng LLM làm lõi.
- Dataset khách hàng chỉ dùng làm scenario, test và reference.
- Log chỉ phục vụ QA/demo, không phải lưu trữ production.
- Không dùng database trong MVP.

## Chạy Local

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Chạy Test

```powershell
pytest
python -m src.evaluation
```

## Deploy Streamlit Community Cloud

Nếu repo GitHub chứa trực tiếp thư mục này, entrypoint là:

```text
app.py
```

Nếu repo chứa nhiều thư mục và app nằm trong thư mục con, entrypoint là:

```text
chat-first-budget-planner/app.py
```

Không push `.venv` lên GitHub. Streamlit Cloud sẽ cài dependencies từ `requirements.txt`.

## Cấu Trúc

```text
chat-first-budget-planner/
|-- app.py
|-- data/
|   |-- published/faq_published.csv
|   |-- splits/final_test_questions.csv
|-- src/
|   |-- budget_engine.py
|   |-- conversation_state.py
|   |-- domain.py
|   |-- evaluation.py
|   |-- goal_checker.py
|   |-- input_parser.py
|   |-- intent_matcher.py
|   |-- preprocessing.py
|   |-- query_logger.py
|   |-- response_generator.py
|   |-- validators.py
|-- tests/
|-- logs/
|-- requirements.txt
|-- README.md
```

## Demo Script

1. Bấm `Lập kế hoạch ngân sách`.
2. Nhập thông tin vào form trong chat.
3. Bấm `Tạo kế hoạch`.
4. Xem kết quả gồm metric cards, allocation chart và goal progress.
5. Hỏi tiếp: `Nếu tôi giảm chi linh hoạt 1 triệu thì sao?`
6. Hỏi FAQ: `Quỹ khẩn cấp nên có bao nhiêu tiền?`
