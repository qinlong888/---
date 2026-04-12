"""
查询控制器模块
从 app.py 中抽取的查询处理核心逻辑，负责：
- 流式事件处理与状态更新
- 消息结果组装
- 错误处理与恢复
- 生成状态管理

设计原则：
- 控制器不直接操作 Streamlit UI 组件，而是返回结构化数据
- UI 渲染仍由 app.py 负责，保持关注点分离
- 控制器管理业务流程，UI 层管理展示
"""

import time
from typing import Dict, List, Any, Optional, Generator

from src.core.exceptions import AppError, LLMTimeoutError
from src.core.logger import get_logger
from src.core.constants import Generation

logger = get_logger("query_controller")


class QueryResult:
    """
    查询结果数据类

    封装一次查询的所有输出，包括SQL、结果、回答、思考过程等

    Attributes:
        sql: 生成的SQL语句
        results: 查询结果数据
        answer: 自然语言回答
        reasoning_content: 思考过程内容
        verification_info: 验证信息列表
        probe_content: 数据试探详情
        error_msg: 错误消息
    """

    def __init__(self):
        """初始化查询结果，所有字段默认为空"""
        self.sql: str = ""
        self.results: List[Dict] = []
        self.answer: str = ""
        self.reasoning_content: str = ""
        self.verification_info: List[Dict] = []
        self.probe_content: str = ""
        self.error_msg: str = ""

    def to_message_dict(self) -> Dict[str, Any]:
        """
        将查询结果转换为消息字典，用于存入会话历史

        Returns:
            Dict[str, Any]: 消息字典，包含 role/content/sql/results 等字段
        """
        if self.error_msg and not self.answer:
            return {
                "role": "assistant",
                "content": self.error_msg,
            }
        return {
            "role": "assistant",
            "content": self.answer or "生成完成",
            "sql": self.sql,
            "results": self.results,
            "reasoning_content": self.reasoning_content,
            "verification": self.verification_info,
        }

    @property
    def has_content(self) -> bool:
        """
        判断是否有有效内容

        Returns:
            bool: 是否包含回答、SQL或错误信息
        """
        return bool(self.answer or self.sql or self.error_msg)


class StreamEvent:
    """
    流式事件数据类

    表示流式查询过程中的单个事件

    Attributes:
        type: 事件类型 (thinking/probe/verification/sql/results/answer/error/done)
        data: 事件数据
    """

    def __init__(self, event_type: str, data: Any = ""):
        """
        初始化流式事件

        Args:
            event_type: 事件类型
            data: 事件数据
        """
        self.type = event_type
        self.data = data

    @classmethod
    def from_dict(cls, event_dict: Dict) -> "StreamEvent":
        """
        从字典创建流式事件

        Args:
            event_dict: 事件字典，包含 type 和 data 字段

        Returns:
            StreamEvent: 流式事件实例
        """
        return cls(
            event_type=event_dict.get("type", ""),
            data=event_dict.get("data", ""),
        )


class QueryController:
    """
    查询控制器

    管理查询的完整生命周期，包括：
    - 接收流式事件并更新查询结果
    - 处理中断请求
    - 超时检测
    - 错误恢复

    使用方式:
        controller = QueryController()
        for event in controller.process_stream(stream_generator, session_state):
            # 处理每个事件（更新UI等）
            pass
        result = controller.get_result()
    """

    def __init__(self):
        """初始化查询控制器"""
        self._result = QueryResult()
        self._last_answer_len = 0
        self._start_time = 0.0

    def _check_timeout(self) -> bool:
        """
        检查查询是否超时

        Returns:
            bool: 是否已超时
        """
        if self._start_time <= 0:
            return False
        return (time.time() - self._start_time) > Generation.TIMEOUT

    def _check_stop_requested(self, session_state) -> bool:
        """
        检查用户是否请求停止

        Args:
            session_state: Streamlit session_state 对象

        Returns:
            bool: 是否请求停止
        """
        return getattr(session_state, "stop_requested", False)

    def process_stream(
        self,
        stream_generator: Generator,
        session_state,
    ) -> Generator[StreamEvent, None, None]:
        """
        处理流式查询，逐事件处理并更新内部状态

        Args:
            stream_generator: 流式查询生成器，yield 事件字典
            session_state: Streamlit session_state，用于检查中断请求

        Yields:
            StreamEvent: 处理后的流式事件

        Raises:
            LLMTimeoutError: 查询超时时抛出
        """
        self._start_time = time.time()
        self._result = QueryResult()
        self._last_answer_len = 0

        try:
            for event_dict in stream_generator:
                if self._check_stop_requested(session_state):
                    logger.info("用户请求停止生成")
                    yield StreamEvent("stopped", "")
                    break

                if self._check_timeout():
                    logger.warning("查询超时", elapsed=time.time() - self._start_time)
                    yield StreamEvent("error", "查询超时，请稍后重试")
                    break

                event = StreamEvent.from_dict(event_dict)
                self._update_result(event)
                yield event

        except AppError as e:
            logger.error("查询异常", error=e, error_code=e.error_code)
            self._result.error_msg = e.user_message
            yield StreamEvent("error", e.user_message)

        except Exception as e:
            logger.error("查询未预期异常", error=e)
            self._result.error_msg = f"查询失败: {str(e)}"
            yield StreamEvent("error", self._result.error_msg)

    def _update_result(self, event: StreamEvent):
        """
        根据流式事件更新查询结果

        Args:
            event: 流式事件
        """
        if event.type == "thinking":
            self._result.reasoning_content = event.data

        elif event.type == "probe":
            self._result.probe_content = event.data

        elif event.type == "verification":
            self._result.verification_info = event.data

        elif event.type == "sql":
            self._result.sql = event.data

        elif event.type == "results":
            self._result.results = event.data

        elif event.type == "answer":
            self._result.answer = event.data

        elif event.type == "error":
            self._result.error_msg = event.data

        elif event.type == "done":
            final_data = event.data if isinstance(event.data, dict) else {}
            if final_data.get("sql"):
                self._result.sql = final_data["sql"]
            if final_data.get("results"):
                self._result.results = final_data["results"]
            if final_data.get("answer"):
                self._result.answer = final_data["answer"]
            if final_data.get("reasoning_content"):
                self._result.reasoning_content = final_data["reasoning_content"]
            if final_data.get("verification"):
                self._result.verification_info = final_data["verification"]

    def get_result(self) -> QueryResult:
        """
        获取查询结果

        Returns:
            QueryResult: 当前查询结果
        """
        return self._result

    @staticmethod
    def reset_generation_state(session_state):
        """
        重置生成相关的所有 session_state

        Args:
            session_state: Streamlit session_state 对象
        """
        session_state.is_generating = False
        session_state.stop_requested = False
        session_state.current_question = None
        session_state.generation_start_time = 0

    @staticmethod
    def start_generation(session_state, question: str):
        """
        启动一次新的生成过程

        Args:
            session_state: Streamlit session_state 对象
            question: 用户输入的问题
        """
        session_state.current_question = question
        session_state.is_generating = True
        session_state.stop_requested = False
        session_state.generation_start_time = time.time()

    @staticmethod
    def check_timeout_state(session_state) -> bool:
        """
        检查当前生成是否超时，超时则自动重置状态

        Args:
            session_state: Streamlit session_state 对象

        Returns:
            bool: 是否超时
        """
        is_generating = getattr(session_state, "is_generating", False)
        start_time = getattr(session_state, "generation_start_time", 0)

        if is_generating and start_time > 0:
            if (time.time() - start_time) > Generation.TIMEOUT:
                QueryController.reset_generation_state(session_state)
                return True
        return False
