# TASK - 智能问数系统

## 任务列表

### Phase 1: 项目初始化
- [ ] 创建项目目录结构
- [ ] 创建config/settings.py配置模块
- [ ] 创建requirements.txt

### Phase 2: 基础设施层
- [ ] 实现LLM引擎 (src/llm/engine.py)
- [ ] 实现Embedding嵌入模块 (src/embedding/embedder.py)
- [ ] 实现FAISS向量存储 (src/vectorstore/faiss_store.py)
- [ ] 实现文档解析 (src/document/parser.py)
- [ ] 实现数据库连接 (src/database/connector.py)

### Phase 3: 服务层
- [ ] 实现对话服务 (src/services/chat.py)
- [ ] 实现文档问答服务 (src/services/doc_qa.py)
- [ ] 实现数据库问答服务 (src/services/db_qa.py)

### Phase 4: Web界面
- [ ] 创建主入口 (app.py)
- [ ] 创建智能对话页面 (pages/1_💬_智能对话.py)
- [ ] 创建文档问答页面 (pages/2_📄_文档问答.py)
- [ ] 创建数据库问答页面 (pages/3_🗄️_数据库问答.py)
- [ ] 创建模型管理功能

### Phase 5: 工具脚本
- [ ] 创建模型下载脚本 (scripts/download_model.py)
- [ ] 创建初始化脚本 (scripts/init_project.py)

---

## 任务详细说明

### T1: 项目目录结构

```
智能问数-小模型版本/
├── app.py                      # Streamlit主入口
├── requirements.txt            # 依赖清单
├── config/
│   ├── __init__.py
│   └── settings.py            # 配置管理
├── models/                    # 模型文件目录
│   └── .gitkeep
├── src/
│   ├── __init__.py
│   ├── llm/
│   │   ├── __init__.py
│   │   └── engine.py          # LLM引擎
│   ├── embedding/
│   │   ├── __init__.py
│   │   └── embedder.py        # 向量嵌入
│   ├── vectorstore/
│   │   ├── __init__.py
│   │   └── faiss_store.py     # FAISS向量库
│   ├── document/
│   │   ├── __init__.py
│   │   └── parser.py          # 文档解析
│   ├── database/
│   │   ├── __init__.py
│   │   └── connector.py       # 数据库连接
│   └── services/
│       ├── __init__.py
│       ├── chat.py            # 对话服务
│       ├── doc_qa.py          # 文档问答服务
│       └── db_qa.py           # 数据库问答服务
├── pages/
│   ├── 1_💬_智能对话.py
│   ├── 2_📄_文档问答.py
│   └── 3_🗄️_数据库问答.py
├── data/
│   ├── documents/             # 上传文档
│   ├── vectors/               # 向量索引
│   └── history/               # 对话历史
├── scripts/
│   ├── download_model.py     # 模型下载脚本
│   └── init_project.py       # 项目初始化脚本
└── docs/
    └── 智能问数系统/
        ├── ALIGNMENT_智能问数系统.md
        ├── CONSENSUS_智能问数系统.md
        ├── DESIGN_智能问数系统.md
        └── TASK_智能问数系统.md
```

### T2: 配置模块

- 预置5个小模型配置（ModelScope ID、GGUF文件名、推荐参数）
- 数据库默认配置
- 向量嵌入模型配置

### T3: LLM引擎

- 使用llama-cpp-python加载GGUF模型
- 支持流式输出（生成器）
- 支持对话历史管理
- 线程数和上下文大小可配置

### T4: Embedding嵌入

- 使用sentence-transformers
- 支持多语言（小模型推荐paraphrase-multilingual-MiniLM-L12-v2）
- 支持批量向量化

### T5: FAISS向量存储

- 文本-向量映射存储
- 相似度检索
- 持久化存储（索引保存/加载）

### T6: 文档解析

- 支持PDF/DOCX/TXT解析
- 文本分块处理（chunk_size/overlap可配置）
- 支持大文档分段处理

### T7: 数据库连接

- MySQL连接配置
- Schema信息获取
- 自然语言转SQL（通过LLM）

### T8: 服务层

- ChatService: 对话管理
- DocQA: RAG问答
- DBQA: NL2SQL问答

### T9: Web界面

- Streamlit多页面应用
- 模型状态显示
- 会话管理
- 错误提示

---

## 验收标准

### 功能验收
- [ ] 能加载并切换不同GGUF模型
- [ ] 智能对话支持多轮流式输出
- [ ] 文档问答能上传PDF并基于内容问答
- [ ] 数据库问答能连接MySQL并查询
- [ ] 模型管理能显示和切换模型

### 性能验收
- [ ] 0.5B模型首次响应 < 5秒
- [ ] 内存占用 < 4GB
- [ ] 文档解析 < 10秒（10MB以内）

### 易用性验收
- [ ] pip install后可直接运行
- [ ] 提供模型下载脚本
- [ ] 零配置或最小配置