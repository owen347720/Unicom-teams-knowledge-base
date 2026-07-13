# 精排重排

`Reranker` 端口提供统一的异步接口。`CrossEncoderReranker` 接受可注入的本地评分函数，按固定批次计算 query/document pair 分数，并在线程中运行同步推理，避免阻塞事件循环。模型加载留在组合根，后续可接入任意兼容 Cross-Encoder。

`LLMReranker` 将候选 ID 与文本提交给 LLM，只接受结构化 JSON 排名。解析时拒绝未知 ID 和重复 ID，保证输出始终是输入候选的无重复子集。失败模式支持 `raise` 与 `passthrough`；后者保持粗排顺序，便于可用性优先的部署策略。
