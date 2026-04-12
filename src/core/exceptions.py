"""
统一异常体系模块
定义应用级别的异常层次结构，支持错误码、严重级别和用户友好消息

异常层次:
    AppError (基类)
    ├── DBConnectionError    数据库连接失败
    ├── DBQueryError         数据库查询失败
    ├── DBTimeoutError       数据库查询超时
    ├── DBSchemaError        Schema信息获取失败
    ├── LLMNotLoadedError    LLM模型未加载
    ├── LLMCallError         LLM调用失败
    ├── LLMTimeoutError      LLM调用超时
    ├── LLMParseError        LLM输出解析失败
    ├── SQLExtractionError   SQL提取失败
    ├── SQLSafetyError       SQL安全检查未通过
    ├── SQLExecutionError    SQL执行失败
    ├── VerificationError    验证过程异常
    └── ValidationError      数据校验失败
"""

from typing import Optional, Dict, Any


class AppError(Exception):
    """
    应用基础异常

    Attributes:
        error_code: 错误码，格式 ERR-XX-YYY
        user_message: 用户可见的友好错误提示
        detail: 开发级别的详细错误信息
        severity: 严重级别 (critical/error/warning)
        context: 附加上下文信息
    """

    error_code: str = "ERR-00-000"
    user_message: str = "系统发生未知错误，请稍后重试"
    severity: str = "error"

    def __init__(
        self,
        message: str = "",
        error_code: Optional[str] = None,
        user_message: Optional[str] = None,
        detail: Optional[str] = None,
        severity: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        self.message = message or self.user_message
        self.error_code = error_code or self.error_code
        self.user_message = user_message or self.user_message
        self.detail = detail or message
        self.severity = severity or self.severity
        self.context = context or {}
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        """
        将异常信息转换为字典

        Returns:
            Dict[str, Any]: 包含所有异常信息的字典
        """
        return {
            "error_code": self.error_code,
            "user_message": self.user_message,
            "detail": self.detail,
            "severity": self.severity,
            "context": self.context,
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(code={self.error_code}, severity={self.severity})"


class DBConnectionError(AppError):
    """
    数据库连接失败异常

    场景: 无法连接到数据库服务器、认证失败、数据库不存在
    """
    error_code = "ERR-DB-001"
    user_message = "无法连接到数据库，请检查连接配置是否正确"
    severity = "error"


class DBQueryError(AppError):
    """
    数据库查询失败异常

    场景: SQL语法错误、表不存在、字段不存在
    """
    error_code = "ERR-DB-002"
    user_message = "数据库查询执行失败，请检查查询条件"
    severity = "error"


class DBTimeoutError(AppError):
    """
    数据库查询超时异常

    场景: 查询执行时间超过阈值
    """
    error_code = "ERR-DB-003"
    user_message = "数据库查询超时，请尝试简化查询条件或稍后重试"
    severity = "warning"


class DBSchemaError(AppError):
    """
    Schema信息获取失败异常

    场景: 无法获取表列表、无法获取表结构
    """
    error_code = "ERR-DB-004"
    user_message = "无法获取数据库结构信息，请检查数据库权限"
    severity = "error"


class LLMNotLoadedError(AppError):
    """
    LLM模型未加载异常

    场景: 在模型未加载时尝试调用推理功能
    """
    error_code = "ERR-LLM-001"
    user_message = "AI模型尚未加载，请先在侧边栏加载模型"
    severity = "error"


class LLMCallError(AppError):
    """
    LLM调用失败异常

    场景: API请求失败、Ollama服务不可用、本地模型推理出错
    """
    error_code = "ERR-LLM-002"
    user_message = "AI模型调用失败，请检查模型配置或稍后重试"
    severity = "error"


class LLMTimeoutError(AppError):
    """
    LLM调用超时异常

    场景: 模型推理时间超过阈值
    """
    error_code = "ERR-LLM-003"
    user_message = "AI模型响应超时，请尝试简化问题或稍后重试"
    severity = "warning"


class LLMParseError(AppError):
    """
    LLM输出解析失败异常

    场景: 无法从模型输出中提取JSON、SQL等结构化内容
    """
    error_code = "ERR-LLM-004"
    user_message = "AI模型输出格式异常，无法解析结果"
    severity = "warning"


class SQLExtractionError(AppError):
    """
    SQL提取失败异常

    场景: 无法从模型输出中提取SQL语句
    """
    error_code = "ERR-SQL-001"
    user_message = "无法从AI回答中提取有效的SQL语句，请重新描述您的问题"
    severity = "warning"


class SQLSafetyError(AppError):
    """
    SQL安全检查未通过异常

    场景: SQL包含非SELECT语句、包含危险关键字
    """
    error_code = "ERR-SQL-002"
    user_message = "生成的SQL语句未通过安全检查，已自动拦截"
    severity = "error"


class SQLExecutionError(AppError):
    """
    SQL执行失败异常

    场景: SQL语法错误、表或字段不存在、权限不足
    """
    error_code = "ERR-SQL-003"
    user_message = "SQL语句执行失败，请检查查询是否正确"
    severity = "error"


class VerificationError(AppError):
    """
    验证过程异常

    场景: 增强验证模式中LLM验证调用失败
    """
    error_code = "ERR-VRF-001"
    user_message = "结果验证过程出现异常，将直接展示查询结果"
    severity = "warning"


class ValidationError(AppError):
    """
    数据校验失败异常

    场景: 输入数据格式不正确、必填字段缺失
    """
    error_code = "ERR-VAL-001"
    user_message = "输入数据校验失败，请检查输入内容"
    severity = "warning"
