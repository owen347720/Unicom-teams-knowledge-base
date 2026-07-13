# 模块化 RAG MCP 系统设计

**日期：** 2026-07-13  
**状态：** 已确认  
**文档语言：** 中文

## 1. 背景与目标

本项目建设一个模块化、可插拔、本地优先的 RAG 系统，并使用 Python 官方 MCP SDK 将知识库能力包装为 stdio MCP Server。项目兼顾工程落地与学习教学：架构清晰、文档完整、模块配套面试题、开箱即用且允许替换模型、检索器、重排器、向量库与评估器。

首版不提供 HTTP MCP 服务。模型地址、模型名称和密钥均由部署者提供。Python 工具链采用 Python 3.12、uv 与 pyproject.toml。

## 2. 已确认的架构决策

采用“模块化单体 + 端口适配器 + 配置驱动工厂”架构：

```text
MCP / CLI / Streamlit Dashboard
                ↓
Application Services（摄取、查询、评估、追踪）
                ↓
Domain Pipeline + Ports（领域模型与抽象接口）
                ↓
Adapters（模型、Chroma、BM25、SQLite、Ragas、MarkItDown）
```

- 核心 RAG 编排由项目自行实现，LangChain 仅用于 RecursiveCharacterTextSplitter 等成熟组件。
- LLM、Embedding、Vision LLM、Reranker、VectorStore、Parser、Chunker 与 Evaluator 通过端口抽象。
- MCP 写工具默认关闭，数据管理主要通过 CLI 和 Dashboard 完成。
- SQLite 保存业务元数据；Chroma 保存稠密向量；BM25 使用本地可重建索引；Trace 使用 JSONL。
- stdio 模式下 stdout 仅允许 MCP 协议帧，日志进入文件或 stderr。

## 3. 核心数据流

### 3.1 摄取链路

```text
PDF → MarkItDown Markdown → 图片提取 → Vision LLM 图片描述
→ 图片描述注入上下文 → 标题/段落感知语义分块
→ 元数据与邻接上下文增强 → Embedding
→ Chroma upsert + BM25 更新 + SQLite 状态落库
```

摄取幂等键为 `document_id + content_hash + pipeline_version`。双索引通过任务状态、补偿动作和可重建机制实现最终一致性。

### 3.2 查询链路

```text
问题标准化 → BM25/稠密并行召回 → RRF 融合去重
→ Cross-Encoder 或 LLM 精排 → 上下文预算裁剪
→ LLM 生成带来源引用的答案 → 返回 evidence 与 trace_id
```

## 4. 配置与装配

配置优先级为 `settings.yaml < 环境变量 < CLI 参数`。YAML 不保存明文密钥，敏感值使用环境变量引用。Pydantic 在启动时完成严格校验，Composition Root 根据配置通过工厂创建具体适配器。

## 5. 入口与部署

- MCP：官方 Python MCP SDK，stdio transport。
- CLI：用于摄取、查询、重建索引和评估。
- Dashboard：Streamlit 多页面应用，包含系统纵览、数据浏览、摄取管理、追踪查看、评估面板。
- Docker Compose：MCP 与 Dashboard 使用不同 profile，共享持久化数据卷。
- 远程 stdio：客户端通过 SSH 包装命令转发标准输入输出，不新增 HTTP MCP 接口。

## 6. 可靠性与测试

- SDK 异常在适配器边界转换为稳定的项目错误码。
- 模型调用仅对临时性错误执行有界指数退避。
- 删除采用墓碑标记和补偿清理。
- 测试分为单元、契约、组件、集成、MCP 协议、Dashboard 冒烟和 RAG 质量回归。
- 默认测试使用确定性 Fake，不访问真实模型；真实模型测试使用 `external` 标记。
- 开发遵循 RED → GREEN → REFACTOR → DOC。

## 7. 范围约束

首版不实现分布式任务队列、微服务、HTTP MCP、在线多租户权限系统、CLIP 多模态向量、动态第三方插件发现或跨存储强事务。这些能力仅在实际需求出现时通过 ADR 评估。
