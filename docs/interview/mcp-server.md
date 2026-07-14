# MCP stdio 面试题

## stdio MCP Server 为什么不能向 stdout 打日志？

stdout 是客户端与服务端交换协议帧的通道，普通日志会破坏消息解析。应用日志必须写 stderr 或文件，并通过真实子进程握手测试验证通道纯净。

## 为什么 MCP 工具层不直接实现 RAG 逻辑？

MCP 是接口适配层，只负责参数 Schema、权限提示和错误映射。查询与摄取逻辑放在应用服务后，CLI、Dashboard 和测试可以复用同一套行为。

## 写工具为什么默认关闭？

摄取和删除会改变知识库状态，AI 助手调用时需要更严格的授权边界。默认只读减少误操作；显式启用后，再通过 `readOnlyHint`、`destructiveHint` 等 annotation 告知宿主风险属性。
