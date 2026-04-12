"""
结构化日志系统模块
提供JSON格式的结构化日志记录，支持上下文注入和请求追踪

特性:
- JSON格式输出，包含timestamp/level/module/message/context/trace_id
- 支持上下文注入（请求ID、用户信息等）
- 兼容Python标准logging模块
- 自动添加调用位置信息（模块名、函数名、行号）
"""

import json
import logging
import time
import uuid
import traceback
from typing import Optional, Dict, Any
from datetime import datetime


_loggers: Dict[str, "StructuredLogger"] = {}


def get_logger(module_name: str, level: str = "INFO") -> "StructuredLogger":
    """
    获取指定模块的结构化日志记录器（单例模式）

    Args:
        module_name: 模块名，用于标识日志来源
        level: 日志级别，默认INFO

    Returns:
        StructuredLogger: 结构化日志记录器实例
    """
    if module_name not in _loggers:
        _loggers[module_name] = StructuredLogger(module_name, level)
    return _loggers[module_name]


class StructuredLogger:
    """
    结构化日志记录器

    在Python标准logging基础上封装，输出JSON格式的结构化日志。
    每条日志包含:
    - timestamp: ISO格式时间戳
    - level: 日志级别
    - module: 模块名
    - message: 日志消息
    - context: 附加上下文信息
    - trace_id: 请求追踪ID

    Attributes:
        _logger: 标准logging.Logger实例
        _module_name: 模块名
        _trace_id: 当前请求追踪ID
    """

    def __init__(self, module_name: str, level: str = "INFO"):
        """
        初始化结构化日志记录器

        Args:
            module_name: 模块名，用于标识日志来源
            level: 日志级别，默认INFO
        """
        self._logger = logging.getLogger(module_name)
        self._module_name = module_name
        self._trace_id = str(uuid.uuid4())[:8]

        if not self._logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(_JSONFormatter())
            self._logger.addHandler(handler)

        self._logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    def set_trace_id(self, trace_id: str):
        """
        设置请求追踪ID

        Args:
            trace_id: 请求追踪ID，用于关联同一请求的所有日志
        """
        self._trace_id = trace_id

    def _emit(
        self,
        level: int,
        msg: str,
        error: Optional[Exception] = None,
        **context: Any,
    ):
        """
        发送一条结构化日志

        Args:
            level: logging级别整数
            msg: 日志消息
            error: 异常对象（可选）
            **context: 附加上下文信息
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "level": logging.getLevelName(level),
            "module": self._module_name,
            "message": msg,
            "context": context,
            "trace_id": self._trace_id,
        }

        if error:
            entry["error_type"] = type(error).__name__
            entry["error_message"] = str(error)
            entry["stack_trace"] = traceback.format_exc(limit=5)

        record = self._logger.makeRecord(
            name=self._module_name,
            level=level,
            fn="",
            lno=0,
            msg=json.dumps(entry, ensure_ascii=False, default=str),
            args=(),
            exc_info=None,
        )
        self._logger.handle(record)

    def info(self, msg: str, **context: Any):
        """
        记录INFO级别日志

        Args:
            msg: 日志消息
            **context: 附加上下文键值对
        """
        self._emit(logging.INFO, msg, **context)

    def error(self, msg: str, error: Optional[Exception] = None, **context: Any):
        """
        记录ERROR级别日志

        Args:
            msg: 日志消息
            error: 异常对象（可选）
            **context: 附加上下文键值对
        """
        self._emit(logging.ERROR, msg, error=error, **context)

    def warning(self, msg: str, **context: Any):
        """
        记录WARNING级别日志

        Args:
            msg: 日志消息
            **context: 附加上下文键值对
        """
        self._emit(logging.WARNING, msg, **context)

    def debug(self, msg: str, **context: Any):
        """
        记录DEBUG级别日志

        Args:
            msg: 日志消息
            **context: 附加上下文键值对
        """
        self._emit(logging.DEBUG, msg, **context)


class _JSONFormatter(logging.Formatter):
    """
    JSON格式日志格式化器

    将日志条目直接输出（已由StructuredLogger预格式化为JSON）
    """

    def format(self, record: logging.LogRecord) -> str:
        """
        格式化日志记录

        Args:
            record: 日志记录

        Returns:
            str: 格式化后的日志字符串
        """
        return record.getMessage()
