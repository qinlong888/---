"""
模型管理模块
处理本地模型、API模型和Ollama模型的加载、状态管理
"""

import logging
import streamlit as st
from pathlib import Path

from config import MODELS_CONFIG, MODELS_DIR
from src.llm.engine import ModelManager

logger = logging.getLogger(__name__)


def get_model_manager():
    """
    获取模型管理器实例（存储在session_state中，避免重新初始化）
    这是解决Streamlit重新运行脚本时全局变量被重置的关键
    """
    if "model_manager" not in st.session_state:
        st.session_state.model_manager = ModelManager()
    return st.session_state.model_manager


def get_available_models() -> dict:
    """获取本地已有的模型"""
    available = {}
    for key, config in MODELS_CONFIG.items():
        model_dir = MODELS_DIR / config["model_dir"]
        if model_dir.exists() and any(model_dir.iterdir()):
            available[key] = config
    return available


def load_local_model(model_key: str) -> bool:
    """
    加载本地模型（transformers格式）

    Args:
        model_key: 模型配置key

    Returns:
        bool: 加载是否成功
    """
    model_manager = get_model_manager()
    config = MODELS_CONFIG.get(model_key)

    if not config:
        st.error(f"未找到模型配置: {model_key}")
        return False

    model_path = str(MODELS_DIR / config["model_dir"])
    if not Path(model_path).exists():
        st.error(f"模型目录不存在: {model_path}")
        st.info("请先下载模型到 `models/` 目录")
        return False

    with st.spinner(f"正在加载模型 {config['name']}..."):
        success = model_manager.switch_model(
            model_key=model_key,
            model_config=config,
            model_path=model_path,
        )

    if success:
        st.session_state.model_loaded = True
        st.session_state.current_model_key = model_key
        st.session_state.engine_type = "local"
        return True
    else:
        st.session_state.model_loaded = False
        st.session_state.current_model_key = None
        st.session_state.engine_type = None
        return False


def load_api_model(api_key: str, base_url: str, model: str, enable_thinking: bool = False) -> bool:
    """
    加载API模型

    Args:
        api_key: API密钥
        base_url: API基础URL
        model: 模型名称
        enable_thinking: 是否启用思考模式

    Returns:
        bool: 加载是否成功
    """
    model_manager = get_model_manager()

    if not api_key.strip():
        st.error("请输入API Key")
        return False

    with st.spinner(f"正在连接API: {model}..."):
        success = model_manager.load_api_model(
            api_key=api_key.strip(),
            base_url=base_url.strip(),
            model=model,
            enable_thinking=enable_thinking,
        )

    if success:
        st.session_state.model_loaded = True
        st.session_state.current_model_key = model
        st.session_state.engine_type = "api"
        return True
    else:
        st.session_state.model_loaded = False
        st.session_state.current_model_key = None
        st.session_state.engine_type = None
        return False


def load_ollama_model(base_url: str, model: str) -> bool:
    """
    加载Ollama模型

    Args:
        base_url: Ollama服务地址
        model: 模型名称

    Returns:
        bool: 加载是否成功
    """
    model_manager = get_model_manager()

    with st.spinner(f"正在连接Ollama: {model}..."):
        success = model_manager.load_ollama_model(
            base_url=base_url.strip(),
            model=model,
        )

    if success:
        st.session_state.model_loaded = True
        st.session_state.current_model_key = model
        st.session_state.engine_type = "ollama"
        return True
    else:
        st.session_state.model_loaded = False
        st.session_state.current_model_key = None
        st.session_state.engine_type = None
        return False


def unload_model():
    """卸载当前模型"""
    model_manager = get_model_manager()
    model_manager.unload()
    st.session_state.model_loaded = False
    st.session_state.current_model_key = None
    st.session_state.engine_type = None


def is_model_loaded() -> bool:
    """检查模型是否已加载"""
    model_manager = get_model_manager()
    return model_manager.is_loaded()


def get_model_status() -> dict:
    """
    获取模型状态信息

    Returns:
        dict: {is_loaded, model_key, engine_type, model_name}
    """
    model_manager = get_model_manager()
    engine = model_manager.get_current_engine()
    engine_type = model_manager.get_engine_type()
    model_key = model_manager.get_current_model_key()

    is_loaded = False
    if engine is not None:
        try:
            is_loaded = engine.is_loaded()
        except Exception as e:
            logger.error(f"检查engine状态时出错: {e}")

    model_name = "未知"
    if is_loaded:
        if engine_type == "local" and model_key:
            model_name = MODELS_CONFIG.get(model_key, {}).get("name", model_key)
        elif engine_type == "api":
            model_name = model_key or "API模型"
        elif engine_type == "ollama":
            model_name = f"Ollama: {model_key}"

    return {
        "is_loaded": is_loaded,
        "model_key": model_key,
        "engine_type": engine_type,
        "model_name": model_name,
    }
