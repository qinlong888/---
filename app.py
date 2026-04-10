"""
主应用入口
整合模型管理 + 数据库问答 + 连接管理
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import pandas as pd

from config import CHAT_CONFIG
from src.utils.session_state import init_session_state
from src.utils.model_helper import get_model_status
from src.components.sidebar import render_sidebar
from src.components.chat import (
    render_messages, render_chat_input,
    render_thinking_placeholder, render_verification_placeholder,
    render_sql_placeholder, render_results_placeholder, render_answer_placeholder,
    update_thinking_content, update_verification_content,
    update_sql_content, update_results_content, update_answer_content,
)

st.set_page_config(
    page_title="智能数据库问答",
    page_icon="🗄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
    - "最近一个月的订单数量趋势"
    """)
    st.stop()

render_messages(st.session_state.db_qa_messages)

if prompt := render_chat_input():
    st.session_state.db_qa_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        thinking_placeholder = render_thinking_placeholder()
        verification_placeholder = render_verification_placeholder()
        sql_placeholder = render_sql_placeholder()
        results_placeholder = render_results_placeholder()
        answer_placeholder = render_answer_placeholder()

        try:
            result = st.session_state.db_qa_service.query(
                question=prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                enhanced_mode=enhanced_mode,
            )

            if isinstance(result, str):
                answer_placeholder.markdown(result)
                st.session_state.db_qa_messages.append({
                    "role": "assistant",
                    "content": result,
                })
            else:
                sql = result.get("sql", "")
                results = result.get("results", [])
                answer = result.get("answer", "")
                reasoning = result.get("reasoning_content", "")
                verification = result.get("verification", [])

                update_thinking_content(thinking_placeholder, reasoning)
                update_verification_content(verification_placeholder, verification)
                update_sql_content(sql_placeholder, sql)
                update_results_content(results_placeholder, results)
                update_answer_content(answer_placeholder, answer)

                st.session_state.db_qa_messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sql": sql,
                    "results": results,
                    "reasoning_content": reasoning,
                    "verification": verification,
                })

        except Exception as e:
            full_response = f"查询失败: {str(e)}"
            answer_placeholder.error(full_response)
            st.session_state.db_qa_messages.append({
                "role": "assistant",
                "content": full_response,
            })