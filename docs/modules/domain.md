# 领域核心

`modular_rag.domain` 保存不依赖数据库、模型 SDK 和入口框架的业务对象。对象使用 frozen dataclass 表达不可变快照，集合字段转换为只读 Mapping。

## 主要对象

- `Document` 与 `DocumentVersion`：逻辑文档及其可追踪内容版本。
- `Chunk`、`EmbeddedChunk` 与 `ScoredChunk`：摄取和检索阶段的数据载体。
- `QueryRequest`、`QueryResult` 与 `Evidence`：查询用例的输入输出。
- `TraceEvent`：结构化链路事件。
- `EvaluationReport`：可比较的评估结果。
- `DomainError`：可安全映射到 MCP/CLI 的稳定错误。

领域对象不读取环境变量、不执行 I/O，也不导入具体 Provider SDK。
