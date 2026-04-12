"""
LLM引擎 - 使用transformers加载safetensors模型
支持流式输出、对话历史管理、多模型切换
"""

import os
import json
import logging
from pathlib import Path
from typing import List, Dict, Generator, Optional, Any
from dataclasses import dataclass, field

from config import CHAT_CONFIG, HISTORY_DIR

logger = logging.getLogger(__name__)


@dataclass
class ModelInfo:
    """模型信息"""
    model_key: str
    model_path: str
    name: str
    n_ctx: int = 2048
    n_threads: int = 4
    n_gpu_layers: int = 0
    is_loaded: bool = False


class LLMEngine:
    """
    LLM推理引擎
    使用transformers加载safetensors格式模型，支持CPU和GPU推理
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        n_ctx: int = 2048,
        n_threads: int = 4,
        n_gpu_layers: int = 0,
        max_history: int = 10,
    ):
        self.model_path = model_path
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.n_gpu_layers = n_gpu_layers
        self.max_history = max_history

        self._model = None
        self._tokenizer = None
        self._conversation_history: List[Dict[str, str]] = []

    def load_model(self, model_path: Optional[str] = None) -> bool:
        """
        加载模型（safetensors目录格式）

        Args:
            model_path: 模型目录路径

        Returns:
            bool: 加载是否成功
        """
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch

            if model_path:
                self.model_path = model_path

            if not self.model_path or not Path(self.model_path).exists():
                logger.error(f"模型目录不存在: {self.model_path}")
                return False

            model_path_obj = Path(self.model_path)

            if model_path_obj.is_file():
                logger.error(f"模型路径应为目录，而非文件: {self.model_path}")
                return False

            logger.info(f"正在加载模型: {self.model_path}")
            logger.info(f"参数: n_ctx={self.n_ctx}, n_threads={self.n_threads}")

            self._tokenizer = AutoTokenizer.from_pretrained(
                str(self.model_path),
                trust_remote_code=True,
            )

            if self._tokenizer.pad_token is None:
                self._tokenizer.pad_token = self._tokenizer.eos_token

            use_gpu = torch.cuda.is_available() and self.n_gpu_layers != 0
            device = "cuda" if use_gpu else "cpu"
            dtype = torch.float16 if use_gpu else torch.float32

            logger.info(f"使用设备: {device}, dtype: {dtype}")
            if use_gpu:
                gpu_name = torch.cuda.get_device_name(0)
                gpu_props = torch.cuda.get_device_properties(0)
                gpu_mem = getattr(gpu_props, 'total_memory', getattr(gpu_props, 'total_mem', 0)) / 1024**3
                logger.info(f"GPU: {gpu_name}, 显存: {gpu_mem:.1f}GB")

            self._model = AutoModelForCausalLM.from_pretrained(
                str(self.model_path),
                dtype=dtype,
                device_map="auto" if use_gpu else None,
                trust_remote_code=True,
                low_cpu_mem_usage=True,
            )

            if not use_gpu:
                self._model = self._model.to("cpu")
                if self.n_threads > 0:
                    torch.set_num_threads(self.n_threads)

            self._model.eval()

            logger.info("模型加载成功")
            return True

        except ImportError as e:
            logger.error(f"transformers未安装，请运行: pip install transformers torch")
            logger.error(f"错误详情: {e}")
            return False
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def unload_model(self):
        """卸载模型，释放内存"""
        if self._model is not None:
            del self._model
            self._model = None
        if self._tokenizer is not None:
            del self._tokenizer
            self._tokenizer = None
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        import gc
        gc.collect()
        logger.info("模型已卸载")

    def is_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self._model is not None and self._tokenizer is not None

    def generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        repeat_penalty: float = 1.1,
        stop: Optional[List[str]] = None,
    ) -> str:
        """
        生成文本（单轮）

        Args:
            prompt: 输入提示词
            max_tokens: 最大生成的token数
            temperature: 温度参数
            top_p: top-p采样参数
            repeat_penalty: 重复惩罚
            stop: 停止词列表

        Returns:
            str: 生成的文本
        """
        if not self.is_loaded():
            raise RuntimeError("模型未加载，请先调用load_model()")

        try:
            import torch

            device = self._model.device

            inputs = self._tokenizer(prompt, return_tensors="pt")
            inputs = {k: v.to(device) for k, v in inputs.items()}

            with torch.no_grad():
                outputs = self._model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    repetition_penalty=repeat_penalty,
                    do_sample=temperature > 0,
                    pad_token_id=self._tokenizer.pad_token_id,
                    eos_token_id=self._tokenizer.eos_token_id,
                )

            input_len = inputs["input_ids"].shape[1]
            generated_ids = outputs[0][input_len:]
            generated_text = self._tokenizer.decode(generated_ids, skip_special_tokens=True)

            return generated_text.strip()

        except Exception as e:
            logger.error(f"生成失败: {e}")
            return f"生成失败: {str(e)}"

    def stream_generate(
        self,
        prompt: str,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        repeat_penalty: float = 1.1,
        stop: Optional[List[str]] = None,
    ) -> Generator[str, None, None]:
        """
        流式生成文本

        Args:
            prompt: 输入提示词
            max_tokens: 最大生成的token数
            temperature: 温度参数
            top_p: top-p采样参数
            repeat_penalty: 重复惩罚
            stop: 停止词列表

        Yields:
            str: 逐步生成的文本片段
        """
        if not self.is_loaded():
            raise RuntimeError("模型未加载，请先调用load_model()")

        try:
            import torch
            from transformers import TextIteratorStreamer
            from threading import Thread

            device = self._model.device

            inputs = self._tokenizer(prompt, return_tensors="pt")
            inputs = {k: v.to(device) for k, v in inputs.items()}

            streamer = TextIteratorStreamer(
                self._tokenizer,
                skip_prompt=True,
                skip_special_tokens=True,
            )

            generation_kwargs = dict(
                **inputs,
                streamer=streamer,
                max_new_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
                repetition_penalty=repeat_penalty,
                do_sample=temperature > 0,
                pad_token_id=self._tokenizer.pad_token_id,
                eos_token_id=self._tokenizer.eos_token_id,
            )

            thread = Thread(target=self._model.generate, kwargs=generation_kwargs)
            thread.start()

            for text in streamer:
                if text:
                    yield text

            thread.join()

        except Exception as e:
            logger.error(f"流式生成失败: {e}")
            yield f"生成失败: {str(e)}"

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        对话模式（多轮）

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他生成参数

        Returns:
            str: 助手回复
        """
        if not self.is_loaded():
            raise RuntimeError("模型未加载，请先调用load_model()")

        prompt = self._build_prompt(messages, system_prompt)
        return self.generate(prompt, **kwargs)

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Generator[str, None, None]:
        """
        流式对话模式

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他生成参数

        Yields:
            str: 逐步生成的回复片段
        """
        if not self.is_loaded():
            raise RuntimeError("模型未加载，请先调用load_model()")

        prompt = self._build_prompt(messages, system_prompt)
        yield from self.stream_generate(prompt, **kwargs)

    def _build_prompt(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None
    ) -> str:
        """
        构建对话prompt（ChatML格式）

        Args:
            messages: 消息列表
            system_prompt: 系统提示词

        Returns:
            str: 格式化的prompt
        """
        prompt_parts = []

        if system_prompt:
            prompt_parts.append(f"<|im_start|>system\n{system_prompt}<|im_end|>\n")

        for msg in messages[-self.max_history:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            prompt_parts.append(f"<|im_start|>{role}\n{content}<|im_end|>\n")

        prompt_parts.append("<|im_start|>assistant\n")
        return "".join(prompt_parts)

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

    def save_history(self, session_id: str):
        """保存对话历史到文件"""
        HISTORY_DIR.mkdir(parents=True, exist_ok=True)
        history_file = HISTORY_DIR / f"{session_id}.json"
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump(self._conversation_history, f, ensure_ascii=False, indent=2)

    def load_history(self, session_id: str) -> bool:
        """从文件加载对话历史"""
        history_file = HISTORY_DIR / f"{session_id}.json"
        if history_file.exists():
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    self._conversation_history = json.load(f)
                return True
            except Exception as e:
                logger.error(f"加载历史失败: {e}")
        return False

    @staticmethod
    def get_default_system_prompt() -> str:
        """获取默认系统提示词"""
        return """你是一个智能助手，专门帮助用户回答问题。
请用简洁、准确的方式回答用户的问题。
如果不知道答案，请如实说明，不要编造信息。"""


class ModelManager:
    """
    模型管理器
    负责管理本地模型和API模型的双模式切换
    """

    def __init__(self):
        self._current_engine = None
        self._current_model_key: Optional[str] = None
        self._engine_type: Optional[str] = None

    def get_current_engine(self):
        """获取当前引擎实例（本地LLMEngine或APIEngine）"""
        return self._current_engine

    def get_current_model_key(self) -> Optional[str]:
        """获取当前模型key"""
        return self._current_model_key

    def get_engine_type(self) -> Optional[str]:
        """获取当前引擎类型: 'local' 或 'api'"""
        return self._engine_type

    def is_loaded(self) -> bool:
        """检查是否有可用引擎"""
        if self._current_engine is None:
            return False
        return self._current_engine.is_loaded()

    def load_local_model(self, model_key: str, model_path: str, **kwargs) -> bool:
        """
        加载本地模型

        Args:
            model_key: 模型配置key
            model_path: 模型目录路径
            **kwargs: 其他参数

        Returns:
            bool: 加载是否成功
        """
        if self._current_engine is not None:
            if hasattr(self._current_engine, 'unload_model'):
                self._current_engine.unload_model()

        self._current_engine = LLMEngine(model_path=model_path, **kwargs)
        success = self._current_engine.load_model()

        if success:
            self._current_model_key = model_key
            self._engine_type = "local"
        else:
            self._current_engine = None
            self._current_model_key = None
            self._engine_type = None

        return success

    def load_api_model(
        self,
        api_key: str,
        base_url: str = "https://api.siliconflow.cn/v1",
        model: str = "Qwen/Qwen3-8B",
        **kwargs
    ) -> bool:
        """
        加载API模型

        Args:
            api_key: API密钥
            base_url: API基础URL
            model: 模型名称
            **kwargs: 其他参数

        Returns:
            bool: 加载是否成功
        """
        from src.llm.api_engine import APIEngine

        if self._current_engine is not None:
            if hasattr(self._current_engine, 'unload_model'):
                self._current_engine.unload_model()

        self._current_engine = APIEngine(
            api_key=api_key,
            base_url=base_url,
            model=model,
            **kwargs
        )

        if self._current_engine.is_loaded():
            self._current_model_key = model
            self._engine_type = "api"
            return True
        else:
            self._current_engine = None
            self._current_model_key = None
            self._engine_type = None
            return False

    def switch_model(self, model_key: str, model_config: Dict, model_path: str) -> bool:
        """
        切换到指定本地模型

        Args:
            model_key: 模型配置key
            model_config: 模型配置字典
            model_path: 模型目录路径

        Returns:
            bool: 切换是否成功
        """
        return self.load_local_model(
            model_key=model_key,
            model_path=model_path,
            n_ctx=model_config.get("n_ctx", 2048),
            n_threads=model_config.get("n_threads", 4),
            n_gpu_layers=model_config.get("n_gpu_layers", 0),
        )

    def load_ollama_model(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:0.5b",
        **kwargs
    ) -> bool:
        """
        加载Ollama模型

        Args:
            base_url: Ollama服务地址
            model: 模型名称
            **kwargs: 其他参数

        Returns:
            bool: 加载是否成功
        """
        from src.llm.ollama_engine import OllamaEngine

        if self._current_engine is not None:
            if hasattr(self._current_engine, 'unload_model'):
                self._current_engine.unload_model()

        self._current_engine = OllamaEngine(
            base_url=base_url,
            model=model,
            **kwargs
        )

        if self._current_engine.is_loaded():
            self._current_model_key = model
            self._engine_type = "ollama"
            return True
        else:
            self._current_engine = None
            self._current_model_key = None
            self._engine_type = None
            return False

    def unload(self):
        """卸载当前引擎"""
        if self._current_engine is not None:
            if hasattr(self._current_engine, 'unload_model'):
                self._current_engine.unload_model()
            self._current_engine = None
            self._current_model_key = None
            self._engine_type = None


model_manager = ModelManager()
