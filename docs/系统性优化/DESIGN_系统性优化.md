# DESIGN - 智能问数系统全面优化设计

## 1. 整体架构图

```mermaid
graph TB
    subgraph UI层
        APP[app.py 入口]
        SIDEBAR[sidebar.py 侧边栏]
        CHAT[chat.py 消息渲染]
        INPUT[input_bar.py 输入栏]
    end

    subgraph 控制层
        QC[query_controller.py 查询控制]
    end

    subgraph 服务层
        DBQA[db_qa.py 问答服务]
    end

    subgraph 基础设施层
        ENGINE[engine.py LLM引擎]
        API[api_engine.py API引擎]
        OLLAMA[ollama_engine.py Ollama引擎]
        CONN[connector.py 数据库连接]
        EXC[exceptions.py 异常体系]
        LOG[logger.py 日志系统]
        CONST[constants.py 常量]
    end

    subgraph 数据层
        CONFIG[settings.py 配置]
        MODELS[api_models.py 模型数据]
        CM[config_manager.py 配置管理]
        SS[session_state.py 状态管理]
    end

    APP --> SIDEBAR
    APP --> CHAT
    APP --> INPUT
    APP --> QC
    QC --> DBQA
    DBQA --> ENGINE
    DBQA --> API
    DBQA --> OLLAMA
    DBQA --> CONN
    DBQA --> EXC
    DBQA --> LOG
    QC --> SS
    SIDEBAR --> CM
    SIDEBAR --> MODELS
```

## 2. 模块依赖关系图

```mermaid
graph LR
    APP[app.py] --> QC[query_controller]
    APP --> COMP[components]
    APP --> SS[session_state]

    QC --> DBQA[db_qa service]
    QC --> EXC[exceptions]
    QC --> LOG[logger]

    DBQA --> ENGINE[llm engines]
    DBQA --> CONN[db connector]
    DBQA --> EXC
    DBQA --> LOG

    COMP[components] --> SS
    COMP --> CM[config_manager]

    ENGINE --> EXC
    ENGINE --> LOG
    CONN --> EXC
    CONN --> LOG
```

## 3. 核心组件设计

### 3.1 统一异常体系 (src/core/exceptions.py)

```python
class AppError(Exception):
    """应用基础异常"""
    error_code: str
    user_message: str
    detail: str
    severity: str  # critical, error, warning

class DBConnectionError(AppError): ...
class DBQueryError(AppError): ...
class DBTimeoutError(AppError): ...
class LLMNotLoadedError(AppError): ...
class LLMCallError(AppError): ...
class LLMTimeoutError(AppError): ...
class SQLExtractionError(AppError): ...
class SQLSafetyError(AppError): ...
class SQLExecutionError(AppError): ...
class VerificationError(AppError): ...
```

### 3.2 结构化日志 (src/core/logger.py)

```python
class StructuredLogger:
    """结构化日志记录器"""

    def info(self, msg, **context): ...
    def error(self, msg, error=None, **context): ...
    def warning(self, msg, **context): ...
    def debug(self, msg, **context): ...

    # 输出格式: JSON
    # {
    #   "timestamp": "2026-04-12T10:00:00",
    #   "level": "ERROR",
    #   "module": "db_qa",
    #   "message": "SQL执行失败",
    #   "context": {"sql": "...", "table": "..."},
    #   "trace_id": "abc123"
    # }
```

### 3.3 查询控制器 (src/controllers/query_controller.py)

将app.py中的流式渲染逻辑抽取到独立控制器：

```python
class QueryController:
    """查询流程控制器"""

    def handle_query(self, question, **params) -> Generator:
        """处理查询请求，返回流式事件"""

    def _process_stream_event(self, event) -> dict:
        """处理流式事件，转换为UI更新指令"""

    def _handle_error(self, error: AppError) -> dict:
        """统一错误处理，返回用户友好的错误信息"""
```

### 3.4 输入栏组件 (src/components/input_bar.py)

从app.py中抽取输入栏逻辑：

```python
def render_input_bar(is_generating: bool) -> Optional[str]:
    """
    渲染输入栏组件

    Args:
        is_generating: 是否正在生成

    Returns:
        Optional[str]: 用户输入的问题，无输入返回None
    """
```

### 3.5 API模型数据分离 (src/llm/api_models.py)

将SILICONFLOW_MODELS和MODEL_CATEGORIES从api_engine.py分离到独立文件。

## 4. 数据流向图

```mermaid
sequenceDiagram
    participant U as 用户
    participant IB as 输入栏
    participant QC as 查询控制器
    participant DBQA as 问答服务
    participant LLM as LLM引擎
    participant DB as 数据库

    U->>IB: 输入问题
    IB->>QC: 提交问题
    QC->>DBQA: stream_query(question)
    DBQA->>DB: 获取Schema信息
    DB-->>DBQA: Schema数据
    DBQA->>DBQA: 检测相关表
    DBQA->>LLM: 生成SQL
    LLM-->>DBQA: SQL文本
    DBQA->>DBQA: 提取&验证SQL
    DBQA->>DB: 执行SQL
    DB-->>DBQA: 查询结果
    DBQA->>LLM: 生成回答
    LLM-->>DBQA: 回答文本
    DBQA-->>QC: 流式事件
    QC-->>IB: UI更新
    IB-->>U: 显示结果
```

## 5. 异常处理策略

```mermaid
graph TD
    A[异常发生] --> B{异常类型}
    B -->|AppError| C[记录结构化日志]
    B -->|其他异常| D[包装为AppError]
    C --> E{严重级别}
    D --> C
    E -->|critical| F[显示通用错误提示+通知管理员]
    E -->|error| G[显示用户友好错误提示]
    E -->|warning| H[显示警告信息]
    G --> I[返回错误事件到UI]
    H --> I
    F --> I
```

## 6. 性能优化策略

### 6.1 流式渲染优化
- **增量更新策略**: 仅在内容变化超过阈值时更新placeholder
- **批量更新**: 将多个小更新合并为一次大更新
- **渲染节流**: 使用时间间隔控制渲染频率（100ms一次）

### 6.2 缓存策略
- **L1缓存**: 内存缓存（Schema信息、试探结果）
- **L2缓存**: Session State缓存（模型状态、连接状态）
- **缓存失效**: 主动失效（数据库重连）+ TTL失效（5分钟）

### 6.3 并行优化
- **试探查询并行化**: 使用ThreadPoolExecutor并行执行多表试探
- **Schema预加载**: 连接数据库时异步预加载Schema信息

## 7. 短期改进与长期演进

### 短期（本次优化）
1. 模块拆分与职责分离
2. 统一异常处理和日志系统
3. 流式渲染性能优化
4. SQL提取和表检测精度提升
5. 代码注释和错误提示完善

### 长期（后续迭代）
1. 引入向量数据库进行语义表检索
2. 支持多数据库类型
3. 实现SQL执行计划分析
4. 建立完整的测试体系（单元+集成+E2E）
5. 引入缓存中间件（Redis）
