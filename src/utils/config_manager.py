"""
配置管理模块
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DB_CONNECTIONS_FILE = PROJECT_ROOT / ".db_connections"
API_CONFIG_FILE = PROJECT_ROOT / ".api_config"
OLLAMA_CONFIG_FILE = PROJECT_ROOT / ".ollama_config"


def load_db_connections() -> dict:
    """加载保存的数据库连接"""
    if DB_CONNECTIONS_FILE.exists():
        try:
            with open(DB_CONNECTIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_db_connections(connections: dict):
    """保存数据库连接"""
    try:
        with open(DB_CONNECTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(connections, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def delete_db_connection(conn_name: str):
    """删除数据库连接"""
    connections = load_db_connections()
    if conn_name in connections:
        del connections[conn_name]
        save_db_connections(connections)


def load_api_config() -> dict:
    """加载API配置"""
    if API_CONFIG_FILE.exists():
        try:
            with open(API_CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_api_config(api_key: str, base_url: str, enable_thinking: bool):
    """保存API配置"""
    try:
        with open(API_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "api_key": api_key,
                "base_url": base_url,
                "enable_thinking": enable_thinking
            }, f)
    except Exception:
        pass


def load_ollama_config() -> dict:
    """加载Ollama配置"""
    if OLLAMA_CONFIG_FILE.exists():
        try:
            with open(OLLAMA_CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_ollama_config(base_url: str, model: str):
    """保存Ollama配置"""
    try:
        with open(OLLAMA_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "base_url": base_url,
                "model": model,
            }, f)
    except Exception:
        pass
