# DESIGN_数据库问答重构

## 整体架构

```mermaid
graph TD
    A[app.py 主页<br>数据库问答] -->|管理| B[ModelManager]
    A -->|使用| C[DBQAService]
    B -->|本地| D[LocalEngine]
    B -->|API| E[APIEngine]
    C -->|连接| F[DBConnector]
    C -->|NL2SQL| B
    F -->|查询| G[(MySQL)]
```

---

## 核心模块设计

### 1. app.py（重构为单一数据库问答页面）
- **职责**：整合模型管理 + 数据库问答于一个页面
- **布局**：
  - 左侧栏：模型管理（本地/API选择、思考模式）+ 数据库连接
  - 主内容：数据库对话界面
- **保留功能**：模型搜索、分类折叠、API Key 持久化

### 2. DBQAService（优化）
- **优化点**：
  1. 更详细的Schema提示词（含字段类型、示例值）
  2. 更严格的SQL安全检查
  3. 结果表格化展示（使用st.dataframe）
  4. 多轮对话上下文（记住之前的SQL和结果）
  5. 错误重试机制
  6. 思考模式集成：NL2SQL阶段也显示思考过程

### 3. 保留的模块
- `src/llm/engine.py` - ModelManager
- `src/llm/api_engine.py` - APIEngine + 思考内容处理
- `src/database/connector.py` - DBConnector

---

## 数据库问答流程（优化后）

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as app.py
    participant D as DBQAService
    participant L as LLM引擎
    participant DB as 数据库

    U->>A: 自然语言问题
    A->>D: query(question)
    D->>DB: get_full_schema_info()
    D->>L: 生成SQL（带思考）
    L-->>D: SQL + 思考
    D->>D: 安全检查
    D->>DB: 执行SQL
    DB-->>D: 查询结果
    D->>L: 生成自然语言回答
    L-->>D: 回答
    D-->>A: (SQL, 结果, 思考, 回答)
    A->>U: 显示（思考折叠，SQL代码块，结果表格，回答）
```

---

## 数据流向

| 步骤 | 输入 | 输出 |
|------|------|------|
| 1 | 用户问题 | NL2SQL提示词（Schema + 问题） |
| 2 | NL2SQL提示词 | SQL语句（带思考） |
| 3 | SQL | 查询结果（DataFrame） |
| 4 | 问题 + SQL + 结果 | 自然语言回答 |
