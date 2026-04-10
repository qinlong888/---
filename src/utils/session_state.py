"""
Session State 初始化模块
确保所有必要的session state变量都被正确初始化
"""

import streamlit as st
from src.services.db_qa import DBQAService
from src.utils.model_helper import get_model_manager


def init_session_state():
    """初始化所有session state变量"""
    if "model_loaded" not in st.session_state:
        st.session_state.model_loaded = False
    if "current_model_key" not in st.session_state:
        st.session_state.current_model_key = None
    if "engine_type" not in st.session_state:
        st.session_state.engine_type = None
    if "db_qa_service" not in st.session_state:
        st.session_state.db_qa_service = DBQAService()
    if "db_connected" not in st.session_state:
        st.session_state.db_connected = False
    if "db_qa_messages" not in st.session_state:
        st.session_state.db_qa_messages = []
    if "selected_saved_connection" not in st.session_state:
        st.session_state.selected_saved_connection = None

    model_manager = get_model_manager()
    if model_manager.is_loaded():
        st.session_state.model_loaded = True
        if st.session_state.current_model_key is None:
            st.session_state.current_model_key = model_manager.get_current_model_key()
        if st.session_state.engine_type is None:
            st.session_state.engine_type = model_manager.get_engine_type()