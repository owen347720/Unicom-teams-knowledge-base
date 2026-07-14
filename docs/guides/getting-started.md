# 快速开始

## 1. 准备环境

安装 Python 3.12 与 uv，在项目根目录执行：

```bash
cp settings.example.yaml settings.yaml
cp .env.example .env
uv sync --all-groups
```

编辑 `.env`，填写 LLM 和 Embedding 的 OpenAI-compatible 地址、密钥与模型名。加载变量并
检查配置：

```bash
set -a
source .env
set +a
uv run modular-rag config-check --path settings.yaml
```

## 2. 建立知识库

```bash
uv run modular-rag ingest ./knowledge/manual.pdf --title "产品手册"
uv run modular-rag documents
uv run modular-rag query "产品的核心能力是什么？"
```

首次摄取会在 `storage.data_dir` 下创建 SQLite、Chroma、BM25 与 Trace 文件。相同文件重复
摄取是幂等的；文件内容变化会生成新版本。

## 3. 启动接口

Dashboard：

```bash
uv run streamlit run src/modular_rag/interfaces/dashboard/app.py
```

stdio MCP Server 通常由 AI 客户端拉起；手工启动命令是：

```bash
RAG_SETTINGS_PATH=settings.yaml uv run modular-rag-mcp
```

此进程的 stdout 是协议通道，不应重定向普通日志到 stdout。默认仅启用只读问答工具。

## 4. 运行评估

黄金集为 JSONL，每行至少包含问题和相关 Chunk ID。执行：

```bash
uv run modular-rag evaluate tests/golden/retrieval.jsonl --json
```

退出码和报告中的门禁状态可用于 CI。自定义指标不调用额外评估模型；Ragas 需要安装
`evaluation` extra 并配置相应模型。
