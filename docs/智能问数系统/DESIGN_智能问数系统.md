# DESIGN - 智能问数系统

## 1. 系统架构

### 1.1 整体架构

```
┌─────────────────────────────────────────────────────────────┐
│                      Streamlit Web UI                       │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ 智能对话  │ │ 文档问答  │ │ 数据库问答│ │ 模型管理  │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       核心服务层                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ ChatService  │  │ DocService   │  │ DBService    │       │
│  │  对话服务    │  │  文档服务    │  │  数据库服务   │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       基础设施层                              │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐             │
│  │ LLM Engine │ │ Vector DB  │ │ Embedding   │             │
│  │ llama.cpp  │ │   FAISS    │ │  Model      │             │
│  └────────────┘ └────────────┘ └────────────┘             │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐             │
│  │ Doc Parser │ │ DB Connector│ │ Config    │             │
│  └────────────┘ └────────────┘ └────────────┘             │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 技术选型

### 2.1 小模型列表（2026年最新，支持ModelScope下载）

| 模型名称 | 参数量 | 显存需求 | 适用场景 | ModelScope ID |
|---------|--------|---------|---------|---------------|
| Qwen3.5-0.8B | 0.8B | <1GB | 嵌入式设备/IoT/手机 | Qwen/Qwen3.5-0.8B |
| Qwen3-0.6B-FP8 | 0.6B | ~2GB | CPU推理/低功耗 | Qwen/Qwen3-0.6B-FP8 |
| Qwen2.5-0.5B-Instruct | 0.5B | ~1.5GB | 边缘设备/极致轻量 | Qwen/Qwen2.5-0.5B-Instruct |
| minimind-3v-moe | ~3B MoE | ~4GB | 中文轻量推理 | minimind-3v-moe |
| huihui-MoE-0.8B-2E | 0.8B MoE | ~2GB | 高效推理 | huihui-ai/Huihui-MoE-0.8B-2E |

### 2.2 技术栈

| 组件 | 技术方案 | 说明 |
|------|---------|------|
| Web框架 | Streamlit | Python原生，快速开发 |
| LLM推理 | llama-cpp-python | 支持GGUF量化模型，CPU推理 |
| 嵌入模型 | sentence-transformers | 本地计算向量 |
| 向量存储 | FAISS | 内存向量库，快速检索 |
| 文档解析 | LangChain + PyPDF2 + python-docx | PDF/Word/TXT解析 |
| 数据库 | SQLAlchemy + PyMySQL | MySQL连接 |
| 模型下载 | modelscope | 国内镜像高速下载 |

---

## 3. 模块设计

### 3.1 LLM引擎模块 (src/llm/engine.py)

**职责**：封装llama-cpp-python，提供统一的模型加载和推理接口

**核心接口**：
```python
class LLMEngine:
    def __init__(self, model_path: str, n_ctx: int = 2048, n_threads: int = 4)
    def load_model(self) -> bool
    def generate(self, prompt: str, max_tokens: int = 512, temperature: float = 0.7) -> str
    def chat(self, messages: List[Dict], **kwargs) -> str
    def stream_generate(self, prompt: str, **kwargs) -> Generator
```

### 3.2 嵌入模块 (src/embedding/embedder.py)

**职责**：文本向量化，支持sentence-transformers

**核心接口**：
```python
class Embedder:
    def __init__(self, model_name: str = "paraphrase-multilingual-MiniLM-L12-v2")
    def embed(self, text: str) -> List[float]
    def embed_documents(self, texts: List[str]) -> List[List[float]]
```

### 3.3 向量存储模块 (src/vectorstore/faiss_store.py)

**职责**：FAISS向量索引管理

**核心接口**：
```python
class FAISSStore:
    def __init__(self, embedding_dim: int = 384)
    def add_documents(self, texts: List[str], embeddings: List[List[float]])
    def similarity_search(self, query_embedding: List[float], k: int = 4) -> List[str]
    def save(self, index_path: str)
    def load(self, index_path: str)
```

### 3.4 文档解析模块 (src/document/parser.py)

**职责**：解析PDF/Word/TXT文档

**核心接口**：
```python
class DocumentParser:
    def parse(self, file_path: str) -> str
    def parse_pdf(self, file_path: str) -> str
    def parse_docx(self, file_path: str) -> str
    def parse_txt(self, file_path: str) -> str
    def chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]
```

### 3.5 数据库服务模块 (src/database/connector.py)

**职责**：MySQL数据库连接和查询

**核心接口**：
```python
class DBConnector:
    def __init__(self, host: str, port: int, user: str, password: str, database: str)
    def connect(self) -> bool
    def execute_query(self, sql: str) -> List[Dict]
    def get_schema(self) -> Dict
    def natural_language_to_sql(self, nl_query: str, schema: Dict) -> str
```

---

## 4. 服务层设计

### 4.1 对话服务 (src/services/chat.py)

**职责**：管理对话上下文，调用LLM生成回复

### 4.2 文档问答服务 (src/services/doc_qa.py)

**职责**：文档上传、向量索引构建、检索增强问答

### 4.3 数据库问答服务 (src/services/db_qa.py)

**职责**：自然语言转SQL，查询结果解释

---

## 5. Web界面设计

### 5.1 页面结构

| 页面 | 路由 | 功能 |
|------|------|------|
| 智能对话 | / | 单轮/多轮对话，流式输出 |
| 文档问答 | /文档问答 | 上传文档，基于文档问答 |
| 数据库问答 | /数据库问答 | 连接数据库，自然语言查询 |

### 5.2 模型管理

- 模型列表配置（预置5个推荐模型）
- 一键下载模型到本地
- 模型切换（重启引擎加载新模型）
- 模型状态显示（已加载/未加载）

---

## 6. 数据流设计

### 6.1 对话流程

```
用户输入 → 构建Prompt(含历史) → LLM推理 → 流式输出 → 显示回复
```

### 6.2 文档问答流程

```
上传文档 → 文档解析 → 文本分块 → 向量化 → 存储FAISS
                                                    ↓
用户问题 → 向量化 → 相似检索 → 构建RAG Prompt → LLM生成 → 返回答案
```

### 6.3 数据库问答流程

```
用户问题 → 获取DB Schema → 构建Prompt → LLM生成SQL → 执行SQL → 解释结果 → 返回
```

---

## 7. 配置管理

### 7.1 配置文件结构

```python
# config/settings.py
MODELS_CONFIG = {
    "qwen3.5-0.8b": {
        "name": "Qwen3.5-0.8B",
        "model_id": "Qwen/Qwen3.5-0.8B",
        "file_name": "qwen3.5-0.8b-instruct.gguf",
        "n_ctx": 2048,
        "memory_required": "1GB"
    },
    # ... 更多模型
}
```

---

## 8. 错误处理策略

| 错误类型 | 处理方式 |
|---------|---------|
| 模型文件不存在 | 提示下载，提供下载链接 |
| 模型加载失败 | 显示详细错误，建议更换模型 |
| 文档解析失败 | 提示支持格式，返回友好错误 |
| 数据库连接失败 | 提示检查配置，提供重试 |
| 内存不足 | 建议使用更小模型，清理资源 |

---

## 9. 性能优化

- 模型量化（Q4_K_M中等量化，平衡速度与效果）
- 向量缓存（避免重复计算）
- 对话历史限制（保留最近10轮）
- 文档分块大小限制（单文档最大10MB）