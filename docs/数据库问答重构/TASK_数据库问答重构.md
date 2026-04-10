# TASK_数据库问答重构

## 原子任务列表

---

### 任务 1: 删除不需要的模块和文件
**输入**：现有项目结构
**输出**：清理后的项目结构
**验收标准**：删除以下文件/目录：
- `src/embedding/` 完整目录
- `src/vectorstore/` 完整目录
- `src/document/` 完整目录
- `src/services/chat.py`
- `src/services/doc_qa.py`
- `pages/1_💬_智能对话.py`
- `pages/2_📄_文档问答.py`
- `data/documents/`、`data/vectors/`（可选保留空文件夹）
**依赖关系**：无

---

### 任务 2: 重写 app.py 为单一数据库问答页面
**输入**：原 app.py 和 pages/3_🗄️_数据库问答.py
**输出**：新的 app.py（整合模型管理+数据库问答）
**验收标准**：
- 左侧栏：模型管理（本地/API、搜索分类、思考模式）+ 数据库连接
- 主内容：数据库对话界面
- 保留 API Key 持久化
**依赖关系**：任务1

---

### 任务 3: 优化 DBQAService（NL2SQL）
**输入**：原 db_qa.py
**输出**：优化后的 db_qa.py
**验收标准**：
- 更详细的 Schema 提示词（含字段类型、示例数据）
- 更严格的 SQL 安全检查
- 结果表格化展示（st.dataframe）
- 多轮对话上下文记忆
- 思考模式集成（NL2SQL阶段也显示思考）
**依赖关系**：无

---

### 任务 4: 更新 settings.py 配置
**输入**：原 settings.py
**输出**：精简后的 settings.py
**验收标准**：
- 删除 EMBEDDING_CONFIG、VECTORSTORE_CONFIG、DOCUMENT_CONFIG
- 保留 DB_CONFIG、CHAT_CONFIG、MODELS_CONFIG
**依赖关系**：无

---

### 任务 5: 测试验证
**输入**：重构后的完整项目
**输出**：功能测试通过
**验收标准**：
- 模型加载（本地+API）正常
- 数据库连接正常
- NL2SQL生成正常
- 思考模式折叠显示正常
- SQL执行和结果展示正常
**依赖关系**：任务1-4
