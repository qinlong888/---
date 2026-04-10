"""
智能数据库问答系统 - 配置文件（精简版）
仅保留数据库问答相关配置
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data"
HISTORY_DIR = DATA_DIR / "history"

for d in [MODELS_DIR, HISTORY_DIR]:
    d.mkdir(parents=True, exist_ok=True)

MODELS_CONFIG = {
    "qwen3.5-0.8b": {
        "name": "Qwen3.5-0.8B",
        "model_id": "Qwen/Qwen3.5-0.8B",
        "model_dir": "Qwen3.5-0.8B",
        "size_display": "~1.6GB",
        "memory_required": "~2GB",
        "recommended": True,
        "description": "2026年3月发布，综合性能最佳",
        "n_ctx": 2048,
        "n_threads": 4,
        "n_gpu_layers": -1,
    },
    "qwen2.5-0.5b": {
        "name": "Qwen2.5-0.5B-Instruct",
        "model_id": "Qwen/Qwen2.5-0.5B-Instruct",
        "model_dir": "Qwen2.5-0.5B-Instruct",
        "size_display": "~1GB",
        "memory_required": "~1.5GB",
        "recommended": True,
        "description": "极致轻量，CPU即可运行",
        "n_ctx": 1024,
        "n_threads": 4,
        "n_gpu_layers": -1,
    },
    "qwen3-0.6b": {
        "name": "Qwen3-0.6B",
        "model_id": "Qwen/Qwen3-0.6B",
        "model_dir": "Qwen3-0.6B",
        "size_display": "~1.2GB",
        "memory_required": "~2GB",
        "recommended": False,
        "description": "支持思考模式，推理能力强",
        "n_ctx": 2048,
        "n_threads": 4,
        "n_gpu_layers": -1,
    },
}

DEFAULT_MODEL_KEY = "qwen3.5-0.8b"

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "",
}

CHAT_CONFIG = {
    "max_history": 10,
    "max_tokens": 4096,
    "temperature": 0.7,
    "top_p": 0.9,
    "repeat_penalty": 1.1,
}

STREAMLIT_CONFIG = {
    "page_title": "智能数据库问答",
    "page_icon": "🗄️",
    "layout": "wide",
    "initial_sidebar_state": "expanded",
}