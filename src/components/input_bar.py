"""
输入栏组件模块
从 app.py 抽取的输入栏 UI 组件，负责：
- 生成中/空闲状态的输入框切换
- 停止按钮/发送按钮切换
- 用户输入处理与消息发送

设计原则：
- 组件只负责 UI 渲染和用户交互
- 状态管理委托给 QueryController
- 返回用户输入，由调用方决定后续处理
"""

import streamlit as st

from src.controllers.query_controller import QueryController


def render_input_bar(is_generating: bool) -> str:
    """
    渲染底部固定输入栏

    根据当前生成状态显示不同的输入界面：
    - 生成中：禁用输入框 + 停止按钮
    - 空闲中：可输入文本框 + 发送按钮

    Args:
        is_generating: 是否正在生成回答

    Returns:
        str: 用户输入的问题文本，无输入返回空字符串
    """
    st.markdown('<div class="fixed-input-container">', unsafe_allow_html=True)

    user_question = ""

    if is_generating:
        col_input, col_stop = st.columns([10, 1], gap="small")
        with col_input:
            st.text_input(
                "输入问题",
                value="",
                placeholder="模型正在回答中...",
                disabled=True,
                label_visibility="collapsed",
                key="disabled_input",
            )
        with col_stop:
            if st.button("⏹", key="stop_button", use_container_width=True):
                QueryController.reset_generation_state(st.session_state)
                st.rerun()
    else:
        with st.form("chat_form", clear_on_submit=True):
            col_input, col_send = st.columns([10, 1], gap="small")
            with col_input:
                user_input = st.text_input(
                    "输入问题",
                    value="",
                    placeholder="输入你的问题...",
                    label_visibility="collapsed",
                    key="user_input_form",
                )
            with col_send:
                submitted = st.form_submit_button("▶", use_container_width=True)

            if submitted and user_input.strip():
                user_question = user_input.strip()
                QueryController.start_generation(st.session_state, user_question)
                st.session_state.db_qa_messages.append({
                    "role": "user",
                    "content": user_question,
                })
                st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)

    return user_question
