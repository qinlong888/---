"""
聊天组件模块
包含消息渲染、对话界面等UI组件
"""

import streamlit as st
import pandas as pd


def render_message(msg: dict):
    """渲染单条消息"""
    role = msg.get("role", "user")
    content = msg.get("content", "")
    sql = msg.get("sql", "")
    results = msg.get("results", [])
    reasoning = msg.get("reasoning_content", "")
    verification = msg.get("verification", [])

    with st.chat_message(role):
        if role == "assistant":
            if reasoning:
                reasoning_html = f'''
<details style="margin: 10px 0; border: 1px solid #ddd; border-radius: 5px; padding: 8px;">
<summary style="cursor: pointer; color: #666;">🧠 思考过程 (点击展开/收起)</summary>
<div style="margin-top: 10px; padding: 10px; background: #f5f5f5; border-radius: 5px; white-space: pre-wrap;">{reasoning}</div>
</details>
'''
                st.markdown(reasoning_html, unsafe_allow_html=True)

            if verification:
                verification_status = "✅ 验证通过" if verification[-1].get("is_valid", False) else "⚠️ 验证未完全通过"
                with st.expander(f"🔍 验证信息 ({len(verification)}次尝试) - {verification_status}"):
                    for v in verification:
                        attempt = v.get("attempt", 1)
                        is_valid = v.get("is_valid", False)
                        feedback = v.get("feedback", "")
                        status_icon = "✅" if is_valid else "❌"
                        st.markdown(f"**第{attempt}次尝试:** {status_icon}")
                        if feedback:
                            st.markdown(f"- 反馈: {feedback}")

            if sql:
                st.markdown("**📝 生成的SQL:**")
                st.code(sql, language="sql")

            if results:
                st.markdown("**📊 查询结果:**")
                try:
                    df = pd.DataFrame(results)
                    st.dataframe(df, use_container_width=True)
                except Exception:
                    import json
                    st.json(results, expanded=False)

        st.markdown(content)


def render_messages(messages: list):
    """渲染所有消息"""
    for msg in messages:
        render_message(msg)


def render_chat_input():
    """渲染聊天输入框，返回用户输入"""
    return st.chat_input("输入你的问题...")


def render_thinking_placeholder():
    """渲染思考过程占位符"""
    return st.empty()


def render_verification_placeholder():
    """渲染验证信息占位符"""
    return st.empty()


def render_sql_placeholder():
    """渲染SQL占位符"""
    return st.empty()


def render_results_placeholder():
    """渲染结果占位符"""
    return st.empty()


def render_answer_placeholder():
    """渲染回答占位符"""
    return st.empty()


def update_thinking_content(placeholder, reasoning: str):
    """更新思考过程内容"""
    if reasoning:
        reasoning_html = f'''
<details style="margin: 10px 0; border: 1px solid #ddd; border-radius: 5px; padding: 8px;">
<summary style="cursor: pointer; color: #666;">🧠 思考过程 (点击展开/收起)</summary>
<div style="margin-top: 10px; padding: 10px; background: #f5f5f5; border-radius: 5px; white-space: pre-wrap;">{reasoning}</div>
</details>
'''
        placeholder.markdown(reasoning_html, unsafe_allow_html=True)


def update_verification_content(placeholder, verification: list):
    """更新验证信息内容"""
    if verification:
        verification_status = "✅ 验证通过" if verification[-1].get("is_valid", False) else "⚠️ 验证未完全通过"
        with placeholder.expander(f"🔍 验证信息 ({len(verification)}次尝试) - {verification_status}"):
            for v in verification:
                attempt = v.get("attempt", 1)
                is_valid = v.get("is_valid", False)
                feedback = v.get("feedback", "")
                status_icon = "✅" if is_valid else "❌"
                st.markdown(f"**第{attempt}次尝试:** {status_icon}")
                if feedback:
                    st.markdown(f"- 反馈: {feedback}")


def update_sql_content(placeholder, sql: str):
    """更新SQL内容"""
    if sql:
        placeholder.markdown("**📝 生成的SQL:**")
        placeholder.code(sql, language="sql")


def update_results_content(placeholder, results: list):
    """更新查询结果内容"""
    if results:
        placeholder.markdown("**📊 查询结果:**")
        try:
            df = pd.DataFrame(results)
            placeholder.dataframe(df, use_container_width=True)
        except Exception:
            import json
            placeholder.json(results, expanded=False)


def update_answer_content(placeholder, answer: str):
    """更新回答内容"""
    placeholder.markdown(answer)