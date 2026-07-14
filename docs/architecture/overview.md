# 系统架构总览

## 设计目标

系统同时服务于实际使用和教学：业务规则与第三方库隔离，所有入口复用同一应用服务，
本地即可运行，并允许在不修改流水线的前提下替换模型与存储实现。

```mermaid
flowchart LR
    A["AI 助手"] -->|stdio MCP| I["接口层"]
    B["终端用户"] -->|CLI| I
    C["运维人员"] -->|Streamlit| I
    I --> Q["QueryService"]
    I --> G["IngestionService"]
    I --> E["EvaluationService"]
    G --> P["解析 / 图片增强 / 智能分块"]
    G --> S[("SQLite 事实来源")]
    G --> V[("Chroma 稠密索引")]
    G --> M[("BM25 稀疏索引")]
    Q --> V
    Q --> M
    Q --> R["RRF / Rerank / 上下文预算"]
    R --> L["LLM 生成与引用校验"]
    G --> T["JSONL Trace"]
    Q --> T
    E --> S
```

## 分层与依赖方向

`domain` 定义不可变领域对象与稳定错误；`application` 编排用例并依赖端口；`adapters`
实现模型、解析器、SQLite、Chroma、BM25 和评估器；`interfaces` 提供 MCP、CLI、
Dashboard；`infrastructure` 负责配置和日志；`bootstrap.py` 是唯一的生产组合根。

依赖方向始终从外向内。应用层不导入 Chroma、HTTPX、Streamlit 或 MCP SDK，因此测试可用
确定性 Fake 替换所有外部边界。工厂/组合根负责根据配置创建实现，而不是让业务对象读取
全局环境变量。

## 关键决策

1. SQLite 保存文档、版本、Chunk、任务与评估报告，是唯一事实来源；向量和 BM25 索引可重建。
2. 图片先由 Vision LLM 转为描述文本，再进入普通文本检索，避免维护第二套多模态向量空间。
3. 稀疏与稠密召回并发执行，RRF 只依赖排名；单路失败允许降级，两路失败返回稳定错误。
4. MCP 固定 stdio，不提供 HTTP/SSE；协议 stdout 与日志完全隔离。
5. 密钥只通过环境变量解析，配置指纹用于复现实验但不暴露明文密钥。

## 扩展点

新增实现时先实现 `application/ports/` 中对应 Protocol，再在组合根注册。核心扩展点包括
LLM、Embedding、Reranker、VectorStore、SparseRetriever、Parser、Chunker、TraceWriter
和 Evaluator。每个适配器必须通过契约测试，不能把供应商异常直接泄漏到接口层。

模块原理见 `docs/modules/`，每个主题的面试题见 `docs/interview/`。
