"""
流式渲染组件模块
从 app.py 抽取的流式渲染逻辑，负责：
- 状态徽章渲染
- SQL/结果/回答的增量更新
- 折叠面板（思考过程/验证记录/试探详情）

设计原则：
- 每个渲染函数只负责单一 UI 元素
- 使用常量定义渲染参数，避免魔法数字
- 渲染频率控制，减少不必要的 DOM 更新
"""

import streamlit as st
import pandas as pd
from typing import Dict, List, Any, Optional

from src.core.constants import Generation


STATUS_BADGES = {
    "thinking": (
        '<span class="status-badge status-thinking">'
        '<span class="dot-bounce"><span></span><span></span><span></span></span>'
        '思考中...</span>'
    ),
    "probe": (
        '<span class="status-badge status-probe">'
        '<span class="dot-bounce"><span></span><span></span><span></span></span>'
        '🔍 数据试探中...</span>'
    ),
    "verification": (
        '<span class="status-badge status-results">🔍 验证中...</span>'
    ),
    "sql": (
        '<span class="status-badge status-sql">📊 执行中...</span>'
    ),
    "results": (
        '<span class="status-badge status-answer">💬 生成回答...</span>'
    ),
    "error": (
        '<span class="status-badge status-error">❌ 出错</span>'
    ),
    "done": (
        '<span class="status-badge status-done">✅ 完成</span>'
    ),
    "stopped": (
        '<span class="status-badge status-error">⏹ 已停止</span>'
    ),
}


def render_status_badge(status_placeholder, event_type: str):
    """
    渲染状态徽章

    Args:
        status_placeholder: Streamlit 占位符
        event_type: 事件类型，用于匹配徽章样式
    """
    badge_html = STATUS_BADGES.get(event_type)
    if badge_html:
        status_placeholder.markdown(badge_html, unsafe_allow_html=True)


def render_sql(sql_placeholder, sql: str):
    """
    渲染 SQL 语句

    Args:
        sql_placeholder: Streamlit 占位符
        sql: SQL 语句文本
    """
    if sql:
        sql_placeholder.markdown("**📝 SQL:**")
        sql_placeholder.code(sql, language="sql")


def render_results(results_placeholder, results: List[Dict]):
    """
    渲染查询结果

    Args:
        results_placeholder: Streamlit 占位符
        results: 查询结果数据列表
    """
    if not results:
        return
    results_placeholder.markdown("**📊 结果:**")
    try:
        df = pd.DataFrame(results)
        results_placeholder.dataframe(df, use_container_width=True)
    except Exception:
        results_placeholder.json(results, expanded=False)


def render_answer_incremental(answer_placeholder, answer: str, last_len: int) -> int:
    """
    增量渲染回答文本

    仅当新增内容超过阈值时才更新 UI，减少 DOM 操作频率

    Args:
        answer_placeholder: Streamlit 占位符
        answer: 当前完整回答文本
        last_len: 上次渲染时的文本长度

    Returns:
        int: 更新后的文本长度
    """
    if len(answer) - last_len >= Generation.RENDER_MIN_DELTA:
        answer_placeholder.markdown(answer)
        return len(answer)
    return last_len


def render_detail_panels(detail_placeholder, result):
    """
    渲染折叠面板（验证记录/思考过程/试探详情）

    Args:
        detail_placeholder: Streamlit 容器
        result: QueryResult 实例，包含 verification_info/reasoning_content/probe_content
    """
    with detail_placeholder:
        if result.verification_info:
            with st.expander(f"🔍 验证记录 ({len(result.verification_info)}次)", expanded=False):
                for v in result.verification_info:
                    _render_verification_item(v)

        if result.reasoning_content:
            with st.expander("🧠 思考过程", expanded=False):
                st.markdown(result.reasoning_content)

        if result.probe_content:
            with st.expander("🔍 数据试探详情", expanded=False):
                st.markdown(result.probe_content)


def _render_verification_item(v: Dict[str, Any]):
    """
    渲染单条验证记录

    Args:
        v: 验证信息字典，包含 attempt/is_valid/feedback/verification_detail 等字段
    """
    attempt = v.get("attempt", 1)
    is_valid = v.get("is_valid", False)
    feedback = v.get("feedback", "")
    verification_detail = v.get("verification_detail", "")
    icon = "✅" if is_valid else "❌"

    st.markdown(f"### 第{attempt}次尝试: {icon}")

    if verification_detail:
        st.markdown(verification_detail)

    if feedback:
        st.warning(f"**反馈**: {feedback}")

    st.divider()
