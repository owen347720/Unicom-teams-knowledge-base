# 端口与测试 Fakes

`modular_rag.ports` 使用 `Protocol` 定义模型、解析、分块、检索、重排、仓储、追踪和评估能力。应用层只依赖这些协议，具体 SDK 由后续 adapters 实现。

## 契约原则

- 方法使用领域对象作为输入输出，不暴露 SDK 类型。
- 异步端口表示可能发生 I/O，不保证实现一定访问网络。
- Provider 异常必须在适配器边界转换成稳定项目错误。
- `@runtime_checkable` 只用于轻量结构检查，静态正确性由 mypy 保证。

`tests/fakes` 提供确定性实现。Fake Embedding 基于输入哈希生成固定向量；Fake 模型可以注入响应和领域错误；内存检索与仓储用于后续流水线集成测试。
