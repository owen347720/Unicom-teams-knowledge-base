# MCP stdio 服务

服务使用官方 `mcp` Python SDK 的稳定 v1 系列，并约束为 `mcp>=1.28,<2`。截至 2026-07-13，官方仍将 v2 标记为预发布且不建议生产使用，因此避免自动跨入破坏性版本。参考：[官方 Python SDK](https://github.com/modelcontextprotocol/python-sdk)、[官方测试指南](https://py.sdk.modelcontextprotocol.io/testing/)。

`create_mcp_server()` 通过依赖注入接收查询与摄取应用服务，只注册工具和 Schema；`run_stdio()` 显式固定 `transport="stdio"`，不创建 HTTP/SSE 端点。日志写 stderr，stdout 专用于 MCP 协议帧。

默认仅暴露 `query_knowledge_base` 和 `search_knowledge_base` 两个只读工具。写工具必须同时提供摄取服务并显式设置 `enable_write_tools=True`，其中删除工具带 destructive annotation。领域错误转换为只包含稳定错误码与安全消息的 `ToolError`。
