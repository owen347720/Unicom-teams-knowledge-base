# Changelog

## 1.0.0-rc.1 - 2026-07-14

首个发布候选版本。

### Added

- 结构感知摄取、图片文本增强、内容哈希缓存和版本化 SQLite 事实存储。
- Chroma 稠密检索、BM25 稀疏检索、RRF 融合、双模式重排、引用与上下文预算。
- OpenAI-compatible LLM/Embedding 适配器和配置驱动组合根。
- stdio MCP Server、CLI、五页面 Streamlit Dashboard 与 JSONL Trace。
- 自定义 RAG 指标、可选 Ragas、评估报告对比与质量门禁。
- 非 root Docker 镜像、Compose profiles、备份恢复、基准和发布验证脚本。

### Security

- MCP 写工具默认关闭；容器使用只读根文件系统并移除 Linux capabilities。
- 配置和 Trace 执行密钥脱敏，发布门禁包含依赖审计。
- Chroma 固定为不受 PYSEC-2026-311 影响的 0.6.3，并关闭匿名遥测。

### Known limitations

- Dashboard 不含内置认证，默认仅适合回环地址或 SSH 隧道。
- 写工具尚无路径白名单/文件大小硬限制，仅应处理可信本地资料。
- v1 为单机架构，不提供水平扩展或高可用。
