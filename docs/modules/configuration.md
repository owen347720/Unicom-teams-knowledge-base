# 配置模块

配置模块负责把 YAML、环境变量与 CLI 参数转换成不可变的 `AppSettings`。覆盖优先级为 `YAML < 环境变量 < CLI`，`${ENV_VAR}` 用于从环境读取敏感值。

## 设计要点

- Pydantic 在应用启动时完成类型与必填项校验。
- `SecretStr` 防止密钥出现在对象 repr。
- 配置指纹基于脱敏、稳定排序后的 JSON 计算 SHA-256。
- `settings.yaml` 和 `.env` 属于本地文件，不进入 Git。

## 常见错误

- 将 API Key 直接写入 YAML 并提交。
- 在业务代码中反复读取环境变量，造成请求内配置不一致。
- 允许未知配置静默生效或失效。
