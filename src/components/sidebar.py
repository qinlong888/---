"""
侧边栏组件模块
包含模型管理、数据库连接、问答设置的UI组件
"""

import streamlit as st
from config import MODELS_CONFIG, DB_CONFIG, CHAT_CONFIG, MODELS_DIR
from src.utils.config_manager import (
    load_db_connections, save_db_connections, delete_db_connection,
    load_api_config, save_api_config
)
from src.utils.model_helper import (
    get_model_manager, get_available_models,
    load_local_model, load_api_model, unload_model, get_model_status
)


def render_sidebar():
    """渲染侧边栏，返回用户设置"""
    with st.sidebar:
        st.header("🤖 模型管理")

        engine_type = st.radio(
            "推理模式",
            options=["local", "api"],
            format_func=lambda x: "🖥️ 本地模型" if x == "local" else "☁️ API调用",
            horizontal=True,
            key="engine_type_radio",
        )

        st.divider()

        if engine_type == "local":
            _render_local_model_section()
        else:
            _render_api_model_section()

        st.divider()
        _render_model_status_section()

        st.divider()
        db_connected = _render_database_section()

        st.divider()
        temperature, max_tokens, enhanced_mode = _render_settings_section()

    return {
        "temperature": temperature,
        "max_tokens": max_tokens,
        "enhanced_mode": enhanced_mode,
        "db_connected": db_connected,
    }


def _render_local_model_section():
    """渲染本地模型选择区域"""
    available_models = get_available_models()

    if available_models:
        model_options = {
            f"{cfg['name']} ({cfg['size_display']})": key
            for key, cfg in available_models.items()
        }

        default_idx = 0
        model_status = get_model_status()
        if model_status["model_key"] and model_status["model_key"] in available_models:
            keys = list(model_options.values())
            if model_status["model_key"] in keys:
                default_idx = keys.index(model_status["model_key"])

        selected_display = st.selectbox(
            "选择模型",
            options=list(model_options.keys()),
            index=default_idx,
        )
        selected_key = model_options[selected_display]

        if st.button("🚀 加载本地模型", type="primary", use_container_width=True):
            if load_local_model(selected_key):
                st.rerun()
    else:
        st.warning("⚠️ 未检测到本地模型")
        st.info("请先下载模型到 `models/` 目录")

    with st.expander("📋 所有预置模型"):
        for key, cfg in MODELS_CONFIG.items():
            model_dir = MODELS_DIR / cfg["model_dir"]
            exists = model_dir.exists() and any(model_dir.iterdir())
            status = "✅" if exists else "⬇️"
            st.markdown(f"{status} **{cfg['name']}** - {cfg['size_display']}")


def _render_api_model_section():
    """渲染API模型选择区域"""
    from src.llm.api_engine import SILICONFLOW_MODELS, SILICONFLOW_BASE_URL, MODEL_CATEGORIES

    saved_config = load_api_config()
    saved_api_key = saved_config.get("api_key", "")
    saved_base_url = saved_config.get("base_url", SILICONFLOW_BASE_URL)
    saved_enable_thinking = saved_config.get("enable_thinking", True)

    api_key = st.text_input(
        "API Key",
        type="password",
        value=saved_api_key,
        placeholder="sk-xxxxxxxxxxxxxxxx",
        help="在 siliconflow.cn 获取API Key",
    )

    base_url = st.text_input(
        "API地址",
        value=saved_base_url,
        help="默认为硅基流动，也支持其他OpenAI兼容API",
    )

    enable_thinking = st.toggle(
        "🧠 思考模式",
        value=saved_enable_thinking,
        help="开启后支持思维链的模型会显示思考过程",
    )

    if api_key and (api_key != saved_api_key or base_url != saved_base_url or enable_thinking != saved_enable_thinking):
        save_api_config(api_key, base_url, enable_thinking)

    search_query = st.text_input("🔍 搜索模型", placeholder="输入模型名称搜索...")

    if "api_selected_model" not in st.session_state:
        st.session_state.api_selected_model = None

    grouped_models = {}
    for model_key, cfg in SILICONFLOW_MODELS.items():
        cat = cfg.get("category", "LLM")
        if cat not in grouped_models:
            grouped_models[cat] = []
        grouped_models[cat].append((model_key, cfg))

    if search_query:
        filtered_models = {
            k: v for k, v in SILICONFLOW_MODELS.items()
            if search_query.lower() in k.lower() or search_query.lower() in v.get("name", "").lower()
        }
        if filtered_models:
            search_options = {f"{v['name']} ({v.get('size_display', '')})": k for k, v in filtered_models.items()}
            selected = st.selectbox("选择模型", options=list(search_options.keys()), key="search_model_select")
            st.session_state.api_selected_model = search_options[selected]
        else:
            st.warning("未找到匹配的模型")
    else:
        cat_order = ["LLM", "Thinking", "VL", "Coder", "Embedding", "Reranker", "Speech", "ImageVideo", "MoE"]
        for cat_key in cat_order:
            if cat_key not in grouped_models:
                continue
            cat_info = MODEL_CATEGORIES.get(cat_key, {"icon": "📦", "name": cat_key})
            is_active = st.session_state.api_selected_model is not None and any(
                st.session_state.api_selected_model == k for k, _ in grouped_models[cat_key]
            )
            with st.expander(f"{cat_info.get('icon', '📦')} {cat_info.get('name', cat_key)} ({len(grouped_models[cat_key])})", expanded=is_active):
                cat_options = {f"{cfg['name']} - {cfg.get('size_display', '')}": key for key, cfg in grouped_models[cat_key]}
                selected = st.selectbox("选择", options=list(cat_options.keys()), key=f"cat_{cat_key}")
                st.session_state.api_selected_model = cat_options[selected]

    st.divider()

    current_model_key = st.session_state.api_selected_model
    test_disabled = not api_key.strip() or not current_model_key

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🔗 测试连接", use_container_width=True, disabled=test_disabled):
            if not api_key.strip():
                st.error("请先输入API Key")
            elif not current_model_key:
                st.error("请先选择一个模型")
            else:
                from src.llm.api_engine import APIEngine
                with st.spinner("测试中..."):
                    ok, msg = APIEngine.test_connection(
                        api_key=api_key.strip(),
                        base_url=base_url.strip(),
                        model=current_model_key,
                    )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    with col_b:
        if st.button("🚀 连接API", type="primary", use_container_width=True, disabled=test_disabled):
            if current_model_key:
                if load_api_model(api_key, base_url, current_model_key, enable_thinking):
                    st.rerun()


def _render_model_status_section():
    """渲染模型状态区域"""
    model_status = get_model_status()

    if model_status["is_loaded"]:
        if model_status["engine_type"] == "local":
            st.success(f"✅ 本地模型: {model_status['model_name']}")
            try:
                import torch
                if torch.cuda.is_available():
                    st.info(f"🖥️ GPU: {torch.cuda.get_device_name(0)}")
                else:
                    st.info("💻 CPU模式")
            except Exception:
                pass
        elif model_status["engine_type"] == "api":
            st.success(f"✅ API: {model_status['model_key']}")

        if st.button("🔄 卸载模型", use_container_width=True):
            unload_model()
            st.rerun()
    else:
        st.warning("⚠️ 模型未加载")


def _render_database_section() -> bool:
    """渲染数据库连接区域，返回是否已连接"""
    st.header("🔌 数据库连接")

    saved_connections = load_db_connections()
    db_connected = st.session_state.get("db_connected", False)

    if saved_connections:
        conn_names = list(saved_connections.keys())
        selected_conn = st.selectbox(
            "已保存的连接",
            options=["- 选择连接 -"] + conn_names,
            index=0,
            key="saved_conn_select"
        )

        if selected_conn != "- 选择连接 -":
            conn_data = saved_connections[selected_conn]

            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔗 使用此连接", type="primary", use_container_width=True):
                    with st.spinner("正在连接数据库..."):
                        success = st.session_state.db_qa_service.connect_db(
                            host=conn_data["host"],
                            port=int(conn_data["port"]),
                            user=conn_data["user"],
                            password=conn_data["password"],
                            database=conn_data["database"],
                        )
                        if success:
                            st.session_state.db_connected = True
                            st.success("数据库连接成功")
                            st.rerun()
                        else:
                            st.error("数据库连接失败，请检查配置")
            with col2:
                if st.button("🗑️ 删除", use_container_width=True):
                    delete_db_connection(selected_conn)
                    st.rerun()

            st.divider()
            st.subheader("或新建连接")
        else:
            db_host = st.text_input("主机", value=DB_CONFIG["host"])
            db_port = st.number_input("端口", value=DB_CONFIG["port"], min_value=1, max_value=65535)
            db_user = st.text_input("用户名", value=DB_CONFIG["user"])
            db_password = st.text_input("密码", value=DB_CONFIG["password"], type="password")
            db_database = st.text_input("数据库名", value=DB_CONFIG["database"])
    else:
        db_host = st.text_input("主机", value=DB_CONFIG["host"])
        db_port = st.number_input("端口", value=DB_CONFIG["port"], min_value=1, max_value=65535)
        db_user = st.text_input("用户名", value=DB_CONFIG["user"])
        db_password = st.text_input("密码", value=DB_CONFIG["password"], type="password")
        db_database = st.text_input("数据库名", value=DB_CONFIG["database"])

    if not db_connected:
        conn_name_input = st.text_input("连接名称（可选）", placeholder="例如：生产环境、测试库")

        if st.button("🔗 连接并保存", type="primary", use_container_width=True):
            if not db_database:
                st.error("请输入数据库名")
            else:
                with st.spinner("正在连接数据库..."):
                    success = st.session_state.db_qa_service.connect_db(
                        host=db_host,
                        port=int(db_port),
                        user=db_user,
                        password=db_password,
                        database=db_database,
                    )
                    if success:
                        st.session_state.db_connected = True
                        st.success("数据库连接成功")

                        if conn_name_input.strip():
                            connections = load_db_connections()
                            connections[conn_name_input.strip()] = {
                                "host": db_host,
                                "port": int(db_port),
                                "user": db_user,
                                "password": db_password,
                                "database": db_database,
                            }
                            save_db_connections(connections)
                            st.toast(f"连接已保存为：{conn_name_input.strip()}")

                        st.rerun()
                    else:
                        st.error("数据库连接失败，请检查配置")
    else:
        st.success("✅ 数据库已连接")

        tables = st.session_state.db_qa_service.get_tables()
        if tables:
            with st.expander(f"📋 数据表 ({len(tables)})"):
                for table in tables:
                    st.markdown(f"- `{table}`")

        if st.button("🔌 断开连接", use_container_width=True):
            st.session_state.db_qa_service.disconnect()
            st.session_state.db_connected = False
            st.rerun()

    return db_connected


def _render_settings_section() -> tuple:
    """渲染问答设置区域，返回 (temperature, max_tokens, enhanced_mode)"""
    st.header("⚙️ 问答设置")

    temperature = st.slider(
        "温度 (Temperature)",
        min_value=0.0,
        max_value=1.0,
        value=CHAT_CONFIG["temperature"],
        step=0.1,
        help="值越高，回答越随机；值越低，回答越确定",
    )

    max_tokens = st.slider(
        "最大生成长度",
        min_value=64,
        max_value=200000,
        value=CHAT_CONFIG["max_tokens"],
        step=64,
        help="控制单次生成的最大token数",
    )

    enhanced_mode = st.toggle(
        "🔍 增强验证模式",
        value=False,
        help="开启后：正向生成SQL查询 → 反向验证结果是否正确 → 验证失败则自动重试修正",
    )

    return temperature, max_tokens, enhanced_mode