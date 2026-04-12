"""
API引擎模块
支持硅基流动(SiliconFlow)等OpenAI兼容API
模型配置数据已迁移至 api_models.py
"""

import json
import logging
from typing import List, Dict, Generator, Optional, Any

from src.llm.api_models import SILICONFLOW_BASE_URL, MODEL_CATEGORIES, SILICONFLOW_MODELS

logger = logging.getLogger(__name__)



class APIEngine:
    """
    API推理引擎
    支持硅基流动等OpenAI兼容API
    支持思考模式控制
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = SILICONFLOW_BASE_URL,
        model: str = "Qwen/Qwen2.5-7B-Instruct",
        max_tokens: int = 4096,
        temperature: float = 0.7,
        top_p: float = 0.9,
        enable_thinking: bool = True,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.top_p = top_p
        self.enable_thinking = enable_thinking
        self._conversation_history: List[Dict[str, str]] = []
        self.max_history = 10

    def is_loaded(self) -> bool:
        """检查API是否可用（有API Key即可）"""
        return bool(self.api_key)

    def update_config(self, **kwargs):
        """更新配置"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> str:
        """生成文本（单轮）"""
        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens or self.max_tokens,
                "temperature": temperature or self.temperature,
                "top_p": top_p or self.top_p,
                "stream": False,
            }

            response = httpx.post(url, headers=headers, json=payload, timeout=60.0)
            response.raise_for_status()

            data = response.json()
            return data["choices"][0]["message"]["content"].strip()

        except httpx.HTTPStatusError as e:
            error_msg = f"API请求失败 (HTTP {e.response.status_code})"
            try:
                error_data = e.response.json()
                error_msg += f": {error_data.get('error', {}).get('message', '')}"
            except Exception:
                error_msg += f": {e.response.text[:200]}"
            logger.error(error_msg)
            return f"API错误: {error_msg}"
        except Exception as e:
            logger.error(f"API调用失败: {e}")
            return f"API调用失败: {str(e)}"

    def stream_generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> Generator[str, None, None]:
        """流式生成文本"""
        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens or self.max_tokens,
                "temperature": temperature or self.temperature,
                "top_p": top_p or self.top_p,
                "stream": True,
            }

            with httpx.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

        except httpx.HTTPStatusError as e:
            yield f"API错误: HTTP {e.response.status_code}"
        except Exception as e:
            logger.error(f"API流式调用失败: {e}")
            yield f"API调用失败: {str(e)}"

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> tuple:
        """对话模式（多轮），返回(reasoning_content, content)"""
        api_messages = self._build_api_messages(messages, system_prompt)

        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.model,
                "messages": api_messages,
                "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                "temperature": kwargs.get("temperature", self.temperature),
                "top_p": kwargs.get("top_p", self.top_p),
                "stream": False,
            }

            if self.enable_thinking:
                payload["extra_body"] = {"enable_thinking": True}

            response = httpx.post(url, headers=headers, json=payload, timeout=60.0)
            response.raise_for_status()

            data = response.json()
            msg = data["choices"][0]["message"]
            content = msg.get("content", "").strip()
            reasoning = msg.get("reasoning_content", "").strip()
            return (reasoning, content)

        except httpx.HTTPStatusError as e:
            error_msg = f"API请求失败 (HTTP {e.response.status_code})"
            try:
                error_data = e.response.json()
                error_msg += f": {error_data.get('error', {}).get('message', '')}"
            except Exception:
                pass
            logger.error(error_msg)
            return ("", f"API错误: {error_msg}")
        except Exception as e:
            logger.error(f"API对话失败: {e}")
            return ("", f"API调用失败: {str(e)}")

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Generator[tuple, None, None]:
        """流式对话模式，返回(reasoning_content, content)元组
        reasoning_content: 思考/推理过程内容
        content: 最终答案
        """
        api_messages = self._build_api_messages(messages, system_prompt)

        try:
            import httpx

            url = f"{self.base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            payload = {
                "model": self.model,
                "messages": api_messages,
                "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                "temperature": kwargs.get("temperature", self.temperature),
                "top_p": kwargs.get("top_p", self.top_p),
                "stream": True,
            }

            if self.enable_thinking:
                payload["extra_body"] = {"enable_thinking": True}

            full_reasoning = ""
            full_content = ""
            last_yield_reasoning_len = 0
            last_yield_content_len = 0
            with httpx.stream("POST", url, headers=headers, json=payload, timeout=120.0) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        reasoning = delta.get("reasoning_content", "")
                        content = delta.get("content", "")
                        if reasoning:
                            full_reasoning += reasoning
                        if content:
                            full_content += content

                        if len(full_reasoning) > last_yield_reasoning_len:
                            yield (full_reasoning, "")
                            last_yield_reasoning_len = len(full_reasoning)
                        if len(full_content) > last_yield_content_len:
                            yield ("", full_content)
                            last_yield_content_len = len(full_content)
                    except json.JSONDecodeError:
                        continue

            if len(full_reasoning) > last_yield_reasoning_len:
                yield (full_reasoning, "")

        except httpx.HTTPStatusError as e:
            yield (None, f"API错误: HTTP {e.response.status_code}")
        except Exception as e:
            logger.error(f"API流式对话失败: {e}")
            yield (None, f"API调用失败: {str(e)}")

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

    def add_to_history(self, role: str, content: str):
        """添加对话历史"""
        self._conversation_history.append({"role": role, "content": content})
        if len(self._conversation_history) > self.max_history * 2:
            self._conversation_history = self._conversation_history[-self.max_history * 2:]

    def clear_history(self):
        """清空对话历史"""
        self._conversation_history = []

    def get_history(self) -> List[Dict[str, str]]:
        """获取对话历史"""
        return self._conversation_history.copy()

    @staticmethod
    def get_default_system_prompt() -> str:
        """获取默认系统提示词"""
        return """你是一个智能助手，专门帮助用户回答问题。
请用简洁、准确的方式回答用户的问题。
如果不知道答案，请如实说明，不要编造信息。"""

    @staticmethod
    def test_connection(api_key: str, base_url: str = SILICONFLOW_BASE_URL, model: str = "Qwen/Qwen2.5-7B-Instruct") -> tuple:
        """测试API连接"""
        try:
            import httpx

            url = f"{base_url.rstrip('/')}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": "你好"}],
                "max_tokens": 10,
                "stream": False,
            }

            response = httpx.post(url, headers=headers, json=payload, timeout=30.0)

            if response.status_code == 200:
                data = response.json()
                reply = data["choices"][0]["message"]["content"]
                return True, f"连接成功！模型回复: {reply[:50]}"
            elif response.status_code == 401:
                return False, "API Key无效，请检查"
            elif response.status_code == 429:
                return False, "请求频率超限，请稍后重试"
            else:
                return False, f"HTTP {response.status_code}: {response.text[:100]}"

        except httpx.ConnectError:
            return False, "无法连接到API服务器，请检查网络"
        except Exception as e:
            return False, f"连接测试失败: {str(e)}"
