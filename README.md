# 智能问数系统

基于小模型的本地智能问答系统，支持智能对话、文档问答、数据库问答。

## 功能特性

- 💬 **智能对话**: 基于小模型的自然语言对话
- 📄 **文档问答**: 上传PDF/Word/TXT文档，基于文档内容问答
- 🗄️ **数据库问答**: 连接MySQL数据库，用自然语言查询

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 下载模型

```bash
# 列出可用模型
python scripts/download_model.py --list

# 下载默认模型 (Qwen2.5-0.5B)
python scripts/download_model.py --model qwen2.5-0.5b
```

### 3. 启动系统

```bash
streamlit run app.py
```

### 4. 访问

打开浏览器访问: http://localhost:8501

## 项目结构

```
智能问数-小模型版本/
├── app.py                      # Streamlit主入口
├── requirements.txt             # 依赖清单
├── config/                     # 配置模块
│   └── settings.py            # 配置文件
├── src/                        # 核心模块
│   ├── llm/                   # LLM引擎
│   ├── embedding/             # 文本嵌入
│   ├── vectorstore/           # 向量存储
│   ├── document/             # 文档解析
│   ├── database/             # 数据库连接
│   └── services/             # 服务层
├── pages/                      # Streamlit页面
│   ├── 1_💬_智能对话.py
│   ├── 2_📄_文档问答.py
│   └── 3_🗄️_数据库问答.py
├── scripts/                    # 工具脚本
│   ├── download_model.py     # 模型下载
│   └── init_project.py       # 项目初始化
└── data/                       # 数据目录
    ├── documents/            # 上传文档
    ├── vectors/              # 向量索引
    └── history/              # 对话历史
```

## 预置模型

| 模型 | 参数量 | 显存需求 | 说明 |
|-----|--------|---------|------|
| Qwen2.5-0.5B | 0.5B | ~1.5GB | 极致轻量，CPU运行 |
| Qwen3.5-0.8B | 0.8B | <1GB | 2026年最新，综合性能最佳 |
| Qwen3-0.6B-FP8 | 0.6B | ~2GB | FP8量化，支持思考模式 |
| MiniMind-3V-MOE | ~3B | ~4GB | 国产MoE架构 |
| Huihui-MoE-0.8B | 0.8B | ~2GB | 混合专家架构 |

## 技术栈

- **Web框架**: Streamlit
- **LLM推理**: llama-cpp-python (GGUF格式)
- **文本嵌入**: sentence-transformers
- **向量存储**: FAISS
- **文档解析**: PyPDF2, python-docx
- **数据库**: PyMySQL, SQLAlchemy

## 文档

详细设计文档请参考 `docs/智能问数系统/` 目录:
- `ALIGNMENT_智能问数系统.md` - 需求对齐
- `CONSENSUS_智能问数系统.md` - 需求共识
- `DESIGN_智能问数系统.md` - 系统设计
- `TASK_智能问数系统.md` - 任务分解