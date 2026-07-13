# 命令行接口

CLI 使用 Typer，并通过 `CliServices` 注入与 MCP 相同的查询、摄取、仓储和评估应用服务。提供 `query`、`ingest`、`documents`、`rebuild-index`、`evaluate`、`config-check` 六个命令；参考 [Typer 官方命令文档](https://typer.tiangolo.com/tutorial/commands/) 与 [官方测试指南](https://typer.tiangolo.com/tutorial/testing/)。

每个命令支持 `--json` 机器可读输出。领域错误只向 stderr 输出稳定错误码与安全消息并返回退出码 1；参数校验由 Typer/Click 返回退出码 2。CLI 的创建函数接受依赖注入，便于在不启动模型和数据库的情况下完成命令契约测试。

包安装后提供 `modular-rag` 命令。当前组合根允许通过 `MODULAR_RAG_SERVICE_FACTORY=module:function` 注入服务；完整配置驱动组合根将在发布阶段接通模型地址与本地存储配置。
