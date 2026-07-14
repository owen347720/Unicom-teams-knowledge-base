# 模型适配器

LLM 与 Embedding 通过 OpenAI-compatible HTTP API 接入用户提供的模型地址。适配器只依赖 `httpx`，不把供应商 SDK 类型暴露给应用层。

## 可靠性规则

- 每次请求设置超时，429、5xx 和连接类临时错误执行有界指数退避。
- 4xx 参数或认证错误不重试。
- Embedding 按配置批量调用，并在首次响应后锁定向量维度。
- 响应结构或维度异常转换成稳定 `DomainError`。
- 密钥只用于 Authorization Header，不写入 Trace 或错误详情。
