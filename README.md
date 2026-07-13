# Modular RAG

模块化、本地优先的 RAG 系统，通过 stdio MCP Server 向 AI 助手提供知识库能力。

项目当前处于按 [`docs/dev-spec.md`](docs/dev-spec.md) 实施的早期阶段。

## 开发环境

```bash
cp settings.example.yaml settings.yaml
cp .env.example .env
uv sync --all-groups
make check
```

配置优先级为 YAML、环境变量、CLI 参数依次覆盖。密钥只放在环境变量中。
