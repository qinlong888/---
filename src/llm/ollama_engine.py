"""
Ollama引擎模块
支持通过Ollama本地服务加载和调用模型
"""

import json
import logging
from typing import List, Dict, Generator, Optional

logger = logging.getLogger(__name__)

OLLAMA_DEFAULT_URL = "http://localhost:11434"


class OllamaEngine:
    """
    Ollama推理引擎
    通过Ollama本地API调用模型，支持流式输出
    """

    def __init__(
        self,
        base_url: str = OLLAMA_DEFAULT_URL,
        model: str = "qwen2.5:0.5b",
        temperature: float = 0.7,
        top_p: float = 0.9,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.top_p = top_p
        self._conversation_history: List[Dict[str, str]] = []
        self.max_history = 10

    def is_loaded(self) -> bool:
        """检查Ollama服务是否可用"""
        try:
            import httpx
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", [])]
                return self.model in models or any(m.startswith(self.model.split(":")[0]) for m in models)
            return False
        except Exception:
            return False

    def unload_model(self):
        """卸载模型（Ollama无需特殊处理）"""
        self._conversation_history.clear()

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> tuple:
        """
        对话模式（非流式），返回(reasoning_content, content)

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他生成参数

        Returns:
            tuple: (reasoning_content: str, content: str)
        """
        try:
            import httpx

            api_messages = self._build_api_messages(messages, system_prompt)

            payload = {
                "model": self.model,
                "messages": api_messages,
                "stream": False,
                "options": {
                    "temperature": kwargs.get("temperature", self.temperature),
                    "top_p": kwargs.get("top_p", self.top_p),
                    "num_predict": kwargs.get("max_tokens", 4096),
                },
            }

            response = httpx.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=120.0,
            )
            response.raise_for_status()

            data = response.json()
            content = data.get("message", {}).get("content", "").strip()
            return ("", content)

        except httpx.HTTPStatusError as e:
            logger.error(f"Ollama请求失败: HTTP {e.response.status_code}")
            return ("", f"Ollama错误: HTTP {e.response.status_code}")
        except httpx.ConnectError:
            logger.error("无法连接Ollama服务")
            return ("", "无法连接Ollama服务，请确认Ollama已启动")
        except Exception as e:
            logger.error(f"Ollama对话失败: {e}")
            return ("", f"Ollama调用失败: {str(e)}")

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Generator[tuple, None, None]:
        """
        流式对话模式，返回(reasoning_content, content)元组

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他生成参数

        Yields:
            tuple: (reasoning_delta, content_delta)
        """
        try:
            import httpx

            api_messages = self._build_api_messages(messages, system_prompt)

            payload = {
                "model": self.model,
                "messages": api_messages,
                "stream": True,
                "options": {
                    "temperature": kwargs.get("temperature", self.temperature),
                    "top_p": kwargs.get("top_p", self.top_p),
                    "num_predict": kwargs.get("max_tokens", 4096),
                },
            }

            with httpx.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=120.0,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        content = data.get("message", {}).get("content", "")
                        done = data.get("done", False)
                        if content:
                            yield ("", content)
                        if done:
                            break
                    except json.JSONDecodeError:
                        continue

        except httpx.ConnectError:
            yield ("", "无法连接Ollama服务，请确认Ollama已启动")
        except Exception as e:
            logger.error(f"Ollama流式对话失败: {e}")
            yield ("", f"Ollama调用失败: {str(e)}")

    def _build_api_messages(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """构建API消息格式"""
        api_messages = []

        if system_prompt:
            api_messages.append({"role": "system", "content": system_prompt})

        for msg in messages[-self.max_history * 2:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant", "system"):
                api_messages.append({"role": role, "content": content})

        return api_messages

    @staticmethod
    def list_models(base_url: str = OLLAMA_DEFAULT_URL) -> List[Dict[str, str]]:
        """
        列出Ollama中可用的模型

        Args:
            base_url: Ollama服务地址

        Returns:
            List[Dict]: 模型列表，每项包含name和size
        """
        try:
            import httpx
            resp = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                models = []
                for m in data.get("models", []):
                    size_gb = m.get("size", 0) / (1024 ** 3)
                    models.append({
                        "name": m.get("name", ""),
                        "size": f"{size_gb:.1f}GB",
                        "family": m.get("details", {}).get("family", ""),
                    })
                return models
            return []
        except Exception:
            return []

    @staticmethod
    def test_connection(base_url: str = OLLAMA_DEFAULT_URL) -> tuple:
        """
        测试Ollama连接

        Args:
            base_url: Ollama服务地址

        Returns:
            tuple: (success: bool, message: str)
        """
        try:
            import httpx
            resp = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=5.0)
            if resp.status_code == 200:
                data = resp.json()
                model_count = len(data.get("models", []))
                return True, f"连接成功！发现 {model_count} 个模型"
            return False, f"连接返回异常状态码: {resp.status_code}"
        except httpx.ConnectError:
            return False, "无法连接Ollama服务，请确认Ollama已启动"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"
