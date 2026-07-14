# 配置指南

生产入口默认读取项目根目录 `settings.yaml`；可用 `RAG_SETTINGS_PATH` 指向其他文件。
YAML 中形如 `${RAG_LLM_API_KEY}` 的完整字符串会从环境变量解析，缺失时立即报错。

## 配置区域

| 区域 | 作用 | 重要字段 |
|---|---|---|
| `models.llm` | 回答生成/LLM 重排 | `base_url`、`api_key`、`model`、超时与重试 |
| `models.embedding` | 查询和 Chunk 向量 | 同上；省略时回退到 LLM 配置 |
| `storage` | 本地持久化根目录 | `data_dir` |
| `chunking` | 结构感知分块 | `chunk_size`、`chunk_overlap`、`min_chunk_size` |
| `retrieval` | 混合检索与上下文 | `top_k`、`rrf_k`、`context_max_tokens` |
| `observability` | Trace 输出 | `trace_path` |
| `mcp` | MCP 工具策略 | `allow_write_tools` |
| `evaluation` | 评估器与质量门禁 | `provider`、`thresholds` |

完整模板见 `settings.example.yaml`。路径相对于进程工作目录解析，服务器上建议使用绝对路径
或固定容器工作目录。

## 安全约束

- 不把 API Key 写入 YAML、Git、Trace、命令参数或 Dockerfile。
- `.env` 仅用于本地加载；服务器使用受限环境文件或 Secret 管理能力。
- `mcp.allow_write_tools` 默认为 `false`，只有可信客户端才开启。
- 修改 Embedding 模型会改变索引指纹，需要执行索引重建，不能混用不同维度的向量。

## 配置验证与复现

```bash
uv run modular-rag config-check --path settings.yaml --json
```

验证结果包含脱敏配置指纹。评估报告同时记录配置指纹和数据集指纹，使两次运行可以判断
是否具备可比性。环境变量 `RAG_LLM_MODEL` 的优先级高于 YAML；显式 CLI override 由组合
代码传入时优先级最高。
