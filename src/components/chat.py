"""
聊天组件模块
包含消息渲染等UI组件
"""

import streamlit as st
import pandas as pd


def render_message(msg: dict):
    """
    渲染单条消息

    Args:
        msg: 消息字典，包含role/content/sql/results/reasoning_content/verification
    """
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
<div style="margin-top: 10px; padding: 10px; background: #f5f5f5; border-radius: 5px; white-space: pre-wrap; max-height: 400px; overflow-y: auto;">{reasoning}</div>
</details>
'''
                st.markdown(reasoning_html, unsafe_allow_html=True)

            if verification:
                verification_status = (
                    "✅ 验证通过"
                    if verification[-1].get("is_valid", False)
                    else "⚠️ 验证未完全通过"
                )
                with st.expander(
                    f"🔍 验证信息 ({len(verification)}次尝试) - {verification_status}",
                    expanded=False
                ):
                    for v in verification:
                        attempt = v.get("attempt", 1)
                        is_valid = v.get("is_valid", False)
                        feedback = v.get("feedback", "")
                        verification_detail = v.get("verification_detail", "")
                        status_icon = "✅" if is_valid else "❌"
                        
                        st.markdown(f"### 第{attempt}次尝试: {status_icon}")
                        
                        if verification_detail:
                            st.markdown(verification_detail)
                        elif feedback:
                            st.markdown(f"**反馈**: {feedback}")
                        
                        st.divider()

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
    """
    渲染所有消息

    Args:
        messages: 消息列表
    """
    for msg in messages:
        render_message(msg)
