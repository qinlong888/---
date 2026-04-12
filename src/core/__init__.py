"""
核心基础设施模块
提供统一异常体系、结构化日志、常量定义
"""

from src.core.exceptions import (
    AppError,
    DBConnectionError,
    DBQueryError,
    DBTimeoutError,
    DBSchemaError,
    LLMNotLoadedError,
    LLMCallError,
    LLMTimeoutError,
    LLMParseError,
    SQLExtractionError,
    SQLSafetyError,
    SQLExecutionError,
    VerificationError,
    ValidationError,
)
from src.core.logger import StructuredLogger, get_logger
from src.core.constants import ErrorCode, ErrorSeverity

__all__ = [
    "AppError",
    "DBConnectionError",
    "DBQueryError",
    "DBTimeoutError",
    "DBSchemaError",
    "LLMNotLoadedError",
    "LLMCallError",
    "LLMTimeoutError",
    "LLMParseError",
    "SQLExtractionError",
    "SQLSafetyError",
    "SQLExecutionError",
    "VerificationError",
    "ValidationError",
    "StructuredLogger",
    "get_logger",
    "ErrorCode",
    "ErrorSeverity",
]
