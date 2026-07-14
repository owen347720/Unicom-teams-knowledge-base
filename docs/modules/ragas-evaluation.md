# 可选 Ragas 评估

Ragas 作为 `evaluation` optional extra 提供，不进入默认轻量安装。适配器遵循当前单轮 Schema：`user_input`、`response`、`retrieved_contexts` 和 `reference`，并将模型型指标统一转换为 `EvaluationReport`。参考：[Ragas 官方评估指南](https://docs.ragas.io/en/stable/getstarted/evals/)、[evaluate API](https://docs.ragas.io/en/stable/references/evaluate/)。

`RagasEvaluator` 先通过查询应用服务收集答案与上下文，再调用可注入的 `RagasBackend`。默认后端在实际使用时才动态导入 Ragas；未安装 extra 时返回 `RAGAS_NOT_INSTALLED`，不会影响普通查询、摄取或自定义指标。

报告除指标外还统一记录样本数、输入/输出 token 和估算费用。官方后端能否产生 token/费用取决于所配置 provider 与 token usage parser；没有统计时字段明确为 `null`，不伪造零成本。
