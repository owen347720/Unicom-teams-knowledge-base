# 查询应用服务

`QueryPipeline` 并发执行 BM25 与稠密召回，为两路结果补充独立排名后交给 RRF。任一路失败时继续使用可用通道并标记 `degraded`；两路均失败时返回稳定错误码 `RETRIEVAL_UNAVAILABLE`。

融合候选可选经过 Reranker，再由上下文预算器裁剪并生成引用映射。无证据时不调用 LLM，直接返回明确的空结果；生成阶段受超时保护，未知引用在接口边界前被拒绝。`QueryService` 是供 MCP、CLI 与 Dashboard 复用的稳定门面。

查询完成或超时时写入结构化 Trace，响应包含 `trace_id`，便于从外部调用追踪到内部流水线。
