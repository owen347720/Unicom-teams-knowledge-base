# Modular RAG

一个模块化、本地优先、面向学习的 Python RAG 系统。它将知识库能力封装为仅使用
stdio transport 的 MCP Server，也提供 CLI 与五页面 Streamlit Dashboard。SQLite 保存
事实数据，Chroma 和 BM25 均为本地可重建索引，不依赖外部数据库或队列。

## 能力概览

- 结构感知分块，支持把图片描述和元数据注入 Chunk
- BM25 + 稠密检索，使用 RRF 融合并可选 Cross-Encoder/LLM 重排
- LLM、Embedding、Reranker、VectorStore 通过端口和配置替换
- 摄取与查询全链路 JSONL Trace
- 自定义检索指标与可选 Ragas 评估
- CLI、stdio MCP Server、Streamlit Dashboard 共享同一应用服务

## 本地启动

项目要求 Python 3.12 和 [uv](https://docs.astral.sh/uv/)。先准备配置：

```bash
cp settings.example.yaml settings.yaml
cp .env.example .env
set -a
source .env
set +a
uv sync --all-groups
uv run modular-rag config-check --path settings.yaml
```

模型接口采用 OpenAI-compatible 协议。模型地址、密钥和具体模型名通过 `.env` 提供，
不会写进 YAML 或镜像。摄取、查询与评估示例：

```bash
uv run modular-rag ingest ./knowledge/example.pdf
uv run modular-rag query "这个知识库的主要结论是什么？" --top-k 8
uv run modular-rag evaluate ./tests/golden/retrieval.jsonl --json
```

启动 Dashboard：

```bash
uv run streamlit run src/modular_rag/interfaces/dashboard/app.py
```

## 接入 AI 助手

MCP Server 仅使用 stdio，不监听 HTTP 端口。客户端配置的 command/args 可写为：

```json
{
  "command": "uv",
  "args": ["run", "modular-rag-mcp"],
  "env": {"RAG_SETTINGS_PATH": "/absolute/path/to/settings.yaml"}
}
```

默认只暴露只读问答工具。只有在可信环境中把 `mcp.allow_write_tools` 设为 `true`，才会
注册摄取工具。stdio 模式下 stdout 专用于 MCP 协议，诊断信息写入 stderr 或 Trace 文件。

## 开发与质量检查

```bash
uv run pytest
uv run ruff format --check .
uv run ruff check .
uv run mypy src
```

开发采用 TDD 和端口/适配器分层。开始扩展前建议先阅读：

- [架构总览](docs/architecture/overview.md)
- [数据流](docs/architecture/data-flow.md)
- [快速开始](docs/guides/getting-started.md)
- [配置指南](docs/guides/configuration.md)
- [运行维护](docs/guides/operations.md)
- [完整开发规范](docs/dev-spec.md)

每个核心模块在 `docs/modules/` 有原理和取舍说明，在 `docs/interview/` 有对应面试高频题。

## 部署

本地开发与服务器部署共用同一配置模型。镜像以非 root 运行，Compose 分别提供
`dashboard` 和 `mcp` profile，并通过 `rag-data` 卷持久化。快速启动 Dashboard：

```bash
docker compose --profile dashboard up -d --build
```

stdio MCP 需要由客户端以交互方式拉起，具体命令、SSH 接入、备份和升级步骤见
[部署指南](docs/guides/deployment.md)。
