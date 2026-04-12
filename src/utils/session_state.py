"""
Session State 初始化模块（v4.0 架构优化版）
确保所有必要的session state变量都被正确初始化

v4.0 优化要点：
1. 统一状态初始化：集中管理所有状态变量及默认值
2. 状态一致性检查：自动检测并修复不一致状态
3. 异常状态自动恢复：超时、卡死等异常状态自动重置
4. 数据库连接状态同步：确保session_state与实际连接状态一致
"""

import time

import streamlit as st
from src.services.db_qa import DBQAService
from src.utils.model_helper import get_model_manager

GENERATION_TIMEOUT = 180

SESSION_DEFAULTS = {
    "model_loaded": False,
    "current_model_key": None,
    "engine_type": None,
    "db_qa_service": None,
    "db_connected": False,
    "db_qa_messages": [],
    "selected_saved_connection": None,
    "stop_requested": False,
    "is_generating": False,
    "current_question": None,
    "show_thinking": "",
    "editing_conn": None,
    "generation_start_time": 0,
}


def init_session_state():
    """
    初始化所有session state变量
    包含状态一致性检查和异常状态自动恢复
    """
    for key, default in SESSION_DEFAULTS.items():
        if key not in st.session_state:
            if key == "db_qa_service":
                st.session_state[key] = DBQAService()
            else:
                st.session_state[key] = default

    _sync_model_state()
    _sync_db_connection_state()
    _check_stale_generation_state()


def _sync_model_state():
    """
    同步模型状态
    确保session_state中的模型状态与实际引擎状态一致
    """
    model_manager = get_model_manager()
    if model_manager.is_loaded():
        st.session_state.model_loaded = True
        if st.session_state.current_model_key is None:
            st.session_state.current_model_key = model_manager.get_current_model_key()
        if st.session_state.engine_type is None:
            st.session_state.engine_type = model_manager.get_engine_type()
    else:
        if st.session_state.model_loaded:
            st.session_state.model_loaded = False
            st.session_state.current_model_key = None
            st.session_state.engine_type = None


def _sync_db_connection_state():
    """
    同步数据库连接状态
    确保session_state中的连接状态与实际连接状态一致
    """
    db_service = st.session_state.get("db_qa_service")
    if db_service and db_service.is_connected():
        st.session_state.db_connected = True
    else:
        if st.session_state.db_connected:
            st.session_state.db_connected = False


def _check_stale_generation_state():
    """
    检查并修复过期的生成状态
    如果is_generating为True但没有current_question，说明状态异常
    """
    if not st.session_state.is_generating:
        return

    if st.session_state.current_question is None:
        start_time = st.session_state.get("generation_start_time", 0)
        if start_time > 0 and (time.time() - start_time) > GENERATION_TIMEOUT:
            _reset_generation_state()


def _reset_generation_state():
    """重置所有生成相关状态"""
    st.session_state.is_generating = False
    st.session_state.stop_requested = False
    st.session_state.current_question = None
    st.session_state.generation_start_time = 0
