# 评估运行管理

`EvaluationService` 负责加载黄金 JSONL、调用配置的 Evaluator、保存报告、比较基线并执行阈值门禁。阈值来自 `settings.yaml`，不写死在指标算法中；缺失指标按 0 处理，从而使配置错误或指标丢失安全失败。

SQLite 保存统一报告 JSON、数据集指纹、配置指纹和创建时间。只有数据集与配置指纹都一致的运行才能比较；每个共同指标输出 baseline、current、delta 与 `improved/regressed/unchanged` 状态。

CLI 的 `evaluate` 命令直接兼容 `EvaluationService.evaluate_path()`。`DashboardService` 将异步应用服务和仓储转换为 Streamlit 所需的同步视图数据，并读取 JSONL Trace；页面不直接接触具体适配器。重建全部派生索引需要显式勾选二次确认。
