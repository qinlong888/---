"""
主应用入口（v5.0 系统性优化版）
整合模型管理 + 数据库问答 + 流式输出 + 中断控制

v5.0 优化要点：
1. 架构重构：查询逻辑抽取至 QueryController，app.py 只负责 UI 渲染
2. 统一异常处理：使用 AppError 异常体系，区分用户提示与开发日志
3. 结构化日志：使用 StructuredLogger，支持上下文注入和请求追踪
4. 状态管理：通过 QueryController 统一管理生成状态
5. 流式渲染优化：减少不必要的 DOM 操作，优化渲染频率
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from config import CHAT_CONFIG
from src.utils.session_state import init_session_state
from src.utils.model_helper import get_model_status
from src.components.sidebar import render_sidebar
from src.components.chat import render_message
from src.components.input_bar import render_input_bar
from src.components.stream_renderer import (
    render_status_badge,
    render_sql,
    render_results,
    render_answer_incremental,
    render_detail_panels,
)
from src.controllers.query_controller import QueryController

st.set_page_config(
    page_title="智能数据库问答",
    page_icon="🗄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.stApp, .stAppDeployButton {
    animation: none !important;
}

div[data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
}

.chat-messages-container {
    min-height: calc(100vh - 200px);
    padding-bottom: 120px;
}

.fixed-input-container {
    position: fixed;
    bottom: 0;
    left: 50%;
    transform: translateX(-50%);
    width: 100%;
    max-width: 800px;
    background-color: #ffffff;
    border-top: 1px solid #e5e7eb;
    padding: 16px 24px;
    z-index: 999;
    box-shadow: 0 -4px 12px rgba(0,0,0,0.08);
}

.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 14px;
    border-radius: 20px;
    font-size: 13px;
    font-weight: 500;
}

.status-thinking { background: #fef3c7; color: #92400e; }
.status-sql { background: #dbeafe; color: #1e40af; }
.status-results { background: #d1fae5; color: #065f46; }
.status-answer { background: #ede9fe; color: #5b21b6; }
.status-error { background: #fee2e2; color: #991b1b; }
.status-done { background: #dcfce7; color: #166534; }
.status-probe { background: #e0e7ff; color: #3730a3; }

.dot-bounce {
    display: inline-flex;
    gap: 3px;
}
.dot-bounce span {
    width: 6px;
    height: 6px;
    background: currentColor;
    border-radius: 50%;
    animation: dotBounce 1.4s infinite ease-in-out both;
}
.dot-bounce span:nth-child(1) { animation-delay: -0.32s; }
.dot-bounce span:nth-child(2) { animation-delay: -0.16s; }

@keyframes dotBounce {
    0%, 80%, 100% { transform: scale(0.3); opacity: 0.3; }
    40% { transform: scale(1); opacity: 1; }
}

[data-testid="stSidebar"] + div .main .block-container {
    padding-bottom: 0 !important;
}

section[data-testid="stMain"] > div > div > div > div {
    padding-bottom: 120px;
}
</style>
""", unsafe_allow_html=True)

init_session_state()

settings = render_sidebar()

temperature = settings["temperature"]
max_tokens = settings["max_tokens"]
enhanced_mode = settings["enhanced_mode"]
db_connected = settings["db_connected"]

st.title("🗄️ 数据库智能问答")
st.caption("连接MySQL数据库，用自然语言查询数据")

model_status = get_model_status()

if not model_status.get("is_loaded", False):
    st.info("👈 请先在侧边栏加载模型")
    st.stop()

if not db_connected:
    st.info("👈 请先在侧边栏配置数据库连接")
    st.markdown("""
    ### 使用说明
    1. 在侧边栏填写MySQL数据库连接信息
    2. 点击"连接并保存"按钮
    3. 连接成功后，即可用自然语言查询数据

    ### 示例问题
    - "查询销量前10的产品"
    - "每个部门的平均工资是多少"
    """)
    st.stop()

messages_container = st.container()

with messages_container:
    for msg in st.session_state.db_qa_messages:
        render_message(msg)

is_generating = st.session_state.get("is_generating", False)

if QueryController.check_timeout_state(st.session_state):
    is_generating = False

render_input_bar(is_generating)

current_question = st.session_state.get("current_question")

if current_question and is_generating:
    st.session_state.current_question = None

    with messages_container:
        with st.chat_message("assistant"):
            status_placeholder = st.empty()
            sql_placeholder = st.empty()
            results_placeholder = st.empty()
            answer_placeholder = st.empty()
            detail_placeholder = st.container()

            controller = QueryController()
            last_answer_len = 0

            stream_gen = st.session_state.db_qa_service.stream_query(
                question=current_question,
                temperature=temperature,
                max_tokens=max_tokens,
                enhanced_mode=enhanced_mode,
            )

            for event in controller.process_stream(stream_gen, st.session_state):
                event_type = event.type
                event_data = event.data

                if event_type == "stopped":
                    render_status_badge(status_placeholder, "stopped")
                    break

                if event_type in ("thinking", "probe", "verification", "sql",
                                  "results", "error", "done"):
                    render_status_badge(status_placeholder, event_type)

                if event_type == "sql":
                    render_sql(sql_placeholder, event_data)

                elif event_type == "results":
                    render_results(results_placeholder, event_data)

                elif event_type == "answer":
                    last_answer_len = render_answer_incremental(
                        answer_placeholder, event_data, last_answer_len
                    )

                elif event_type == "error":
                    answer_placeholder.error(event_data)

            result = controller.get_result()

            if result.answer:
                answer_placeholder.markdown(result.answer)

            render_detail_panels(detail_placeholder, result)

            if result.has_content:
                st.session_state.db_qa_messages.append(result.to_message_dict())

            QueryController.reset_generation_state(st.session_state)
            st.rerun()

elif is_generating and not current_question:
    QueryController.reset_generation_state(st.session_state)
    st.rerun()
