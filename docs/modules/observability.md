# 可观测性

摄取、查询和评估使用 `trace_id` 关联多个 Span。`JsonlTraceWriter` 每行写一个 JSON 对象，便于流式读取、故障恢复和 Streamlit 展示。

敏感键在写盘前递归脱敏。应用日志固定写入 stderr，stdout 保留给 MCP stdio 协议。Trace 默认记录 ID、数量、哈希和耗时，不记录完整文档或 Prompt。
