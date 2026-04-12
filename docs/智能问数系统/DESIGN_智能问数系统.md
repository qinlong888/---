# DESIGN - 智能问数系统（v3.0 重构版）

## 1. 系统架构

### 1.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                      Streamlit Web UI                       │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ 智能对话  │ │ 模型管理  │ │ 数据库连接│ │ 问答设置  │       │
│  │ 流式输出  │ │ 中断控制  │ │ 历史管理  │ │ 参数调节  │       │
│  │ 超时保护  │ │ 状态同步  │ │ 自动重连  │ │ 增强验证  │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       核心服务层                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ DBQAService  │  │ ModelManager │  │ ConfigManager│       │
│  │  数据库问答   │  │  模型管理器   │  │  配置管理    │       │
│  │  流式查询     │  │  三引擎切换   │  │  持久化存储   │       │
│  │  Schema缓存   │  │              │  │              │       │
│  │  多表检索     │  │              │  │              │       │
│  │  数据试探     │  │              │  │              │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       引擎层                                │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐             │
│  │ LLMEngine  │ │ APIEngine  │ │OllamaEngine│             │
│  │ transformers│ │ OpenAI API │ │ Ollama API │             │
│  │ 本地推理    │ │ 硅基流动等  │ │ 本地Ollama │             │
│  └────────────┘ └────────────┘ └────────────┘             │
│  ┌────────────┐ ┌────────────┐                             │
│  │DBConnector │ │ Config     │                             │
│  │ MySQL      │ │ Manager    │                             │
│  │ 自动重连    │ │            │                             │
│  └────────────┘ └────────────┘                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. v3.0 重构变更

### 2.1 核心重构项

| 重构项 | 变更前 | 变更后 |
|--------|--------|--------|
| db_qa.py 代码冗余 | 流式/非流式80%重复代码 | 抽取 `_stream_engine_call`/`_stream_generate_sql`/`_stream_generate_answer` 公共方法 |
| Schema获取 | 每次查询重新获取 | 添加5分钟TTL缓存 |
| 增强验证模式 | 简单LLM验证 | 多表联合检索 + 数据试探分析 + 反向验证 + 重试修正 |
| 状态管理 | 回答完成后仍显示"思考中" | `generation_start_time` 超时保护 + `_check_stale_generation_state` 自动恢复 |
| UI布局 | 固定输入框遮挡消息 | 添加 `padding-bottom: 100px` 防遮挡 |
| 数据库连接 | 断开后无重连 | `_ensure_connection()` 自动重连（3次重试） |
| chat.py | 6个未使用的占位符函数 | 精简为2个核心函数 |
| session_state | 无状态一致性检查 | `_sync_model_state` + `_check_stale_generation_state` |

### 2.2 新增功能

| 功能 | 描述 |
|------|------|
| 多表联合检索 | `_detect_relevant_tables()` 基于问题关键词+字段名匹配+行数统计评分排序 |
| 数据试探分析 | `_probe_table_data()` 对数值/文本/日期列进行MIN/MAX/AVG/DISTINCT分析 |
| Schema缓存 | `_schema_cache` + `_schema_cache_time` + `SCHEMA_CACHE_TTL=300s` |
| 生成超时保护 | `GENERATION_TIMEOUT=180s`，超时自动重置状态 |
| 自动重连 | `_ensure_connection()` 3次重试 + 1秒间隔 |
| 行数统计 | Schema信息中包含每表行数，辅助LLM理解数据规模 |

---

## 3. 增强验证模式设计

### 3.1 流程

```
用户输入
  ↓
1. 相关表检测 → _detect_relevant_tables()
   基于问题关键词匹配表名/字段名，按相关性评分排序
  ↓
2. 数据试探 → _probe_table_data()
   对相关表进行数值统计/文本值域/日期范围分析
   将分析结果注入Schema信息
  ↓
3. SQL生成 → _stream_generate_sql()
   带有相关表提示和试探数据的增强Prompt
  ↓
4. SQL执行 → execute_query()
  ↓
5. 反向验证 → _verify_result()
   LLM检查结果是否正确回答问题
   空结果直接判定验证失败
  ↓
6. 验证通过？ → 是 → 生成回答
            → 否 → 反馈修正 → 回到步骤3（最多重试2次）
  ↓
7. 生成回答 → _stream_generate_answer()
```

### 3.2 相关表检测算法

```python
评分规则：
- 表名完整匹配问题: +5.0
- 表名子词匹配问题: +3.0
- 表名前缀匹配问题: +1.5
- 字段名子词匹配问题: +1.0
- 表有数据(行数>0): +0.5

排序: 按总分降序
输出: 取前5个相关表
```

### 3.3 数据试探分析

```python
数值列: SELECT MIN(col), MAX(col), AVG(col) FROM table
文本列: SELECT DISTINCT col FROM table LIMIT 10
日期列: SELECT MIN(col), MAX(col) FROM table
```

---

## 4. 状态管理设计

### 4.1 生成状态生命周期

```
空闲状态 (is_generating=False)
  ↓ 用户提交问题
生成中 (is_generating=True, generation_start_time=now)
  ↓ 流式事件循环
完成/出错/中断 → finally块重置状态
  ↓
空闲状态 (is_generating=False, generation_start_time=0)
```

### 4.2 超时保护

- `GENERATION_TIMEOUT = 180s`
- 每次 `init_session_state()` 检查 `is_generating` 且 `generation_start_time` 超时
- 超时后自动重置所有生成状态

### 4.3 状态一致性检查

- `_sync_model_state()`: 同步 session_state 与实际引擎状态
- 引擎已卸载但 session_state 显示已加载 → 自动修正
- 引擎已加载但 session_state 未记录 → 自动同步

---

## 5. 数据库连接优化

### 5.1 自动重连

```python
_ensure_connection():
  1. 检查 is_connected() → True → 返回
  2. 尝试重连 → MAX_RECONNECT_ATTEMPTS=3次
  3. 每次间隔 RECONNECT_DELAY=1秒
  4. 全部失败 → 抛出 RuntimeError
```

### 5.2 超时控制

```python
pymysql.connect():
  connect_timeout=10s
  read_timeout=30s
  write_timeout=30s
```

---

## 6. 流式输出设计

### 6.1 流式事件协议（v3.0扩展）

```python
{"type": "thinking",    "data": "思考内容（累积）"}
{"type": "verification","data": [{"attempt", "sql", "results_count", "is_valid", "feedback"}]}
{"type": "sql",         "data": "生成的SQL语句"}
{"type": "results",     "data": [{"col": "val"}, ...]}
{"type": "answer",      "data": "回答内容（累积）"}
{"type": "error",       "data": "错误信息"}
{"type": "sql_done",    "data": {"sql", "results", "reasoning_content"}}
{"type": "answer_done", "data": {"answer", "reasoning_content"}}
{"type": "done",        "data": {"sql", "results", "answer", "reasoning_content", "verification"}}
```

### 6.2 公共方法抽取

```python
_stream_engine_call()    # 统一流式引擎调用，消除APIEngine/OllamaEngine/LLMEngine重复代码
_stream_generate_sql()   # 流式SQL生成（含安全检查和执行）
_stream_generate_answer() # 流式回答生成
```

---

## 7. 安全策略

- SQL安全检查：只允许SELECT，禁止DDL/DML
- 禁止SQL注释和多语句
- 禁止危险关键字（INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/TRUNCATE/GRANT/REVOKE等）
- API Key密码输入框
- 数据库密码密码输入框
- 敏感配置文件不入版本控制
- 生成超时保护（180s）
