# 模块化 RAG MCP 系统开发规范（Dev Spec）

> 文档状态：初稿  
> 目标版本：v1.0  
> 技术栈：Python 3.12、uv、MCP stdio、SQLite、Chroma、Streamlit  
> 更新日期：2026-07-13

## 文档使用说明

本文档同时承担产品技术范围、架构约束、开发规范、测试策略和项目排期五类职责。需求变化必须先更新本文档或新增 ADR，再修改实现。所有阶段遵循 `RED → GREEN → REFACTOR → DOC`，未满足测试、文档和验收标准的功能不得标记完成。

术语：

- **文档（Document）**：一次摄取的原始知识载体。
- **分块（Chunk）**：可被检索、引用和生成模型消费的最小知识单元。
- **证据（Evidence）**：最终答案引用的分块及其来源元数据。
- **Trace**：一次摄取、查询或评估操作的全链路事件集合。
- **Provider**：端口接口的一种可替换实现。

---

# 1. 项目概述

## 1.1 项目定义

本项目是一个模块化、可插拔、本地优先的 RAG 系统。系统将 PDF 转换为 Markdown，对文本和图片进行上下文增强，经智能分块后同时构建 BM25 稀疏索引和 Chroma 稠密向量索引；查询时采用双路召回、RRF 融合、可选重排和带来源引用的答案生成。

系统使用 Python 官方 MCP SDK 包装为 stdio MCP Server，使支持 MCP 的 AI 助手能够直接查询知识库。首版不提供 HTTP MCP Transport，也不建设独立 REST API。

## 1.2 项目定位

项目同时面向实际使用和技术学习：

1. 架构清晰，核心数据流可以脱离框架源码讲解。
2. 每个关键模块包含设计文档、代码导读和面试高频题。
3. 默认配置可在单机运行，不依赖 Elasticsearch、Redis、消息队列或远程数据库。
4. 模型、向量库、检索器、重排器、解析器与评估器均可替换。
5. 可通过 Docker Compose 在服务器运行，并保留 stdio MCP 的通信语义。

## 1.3 目标

- 完成 PDF → Markdown → 增强 → 分块 → 双索引的可靠摄取链路。
- 完成 BM25 + Dense → RRF → Rerank → Generation 查询链路。
- 通过 MCP tools 暴露查询和受控的数据管理能力。
- 提供可观测、可回放、可评估的本地开发体验。
- 通过配置切换模型和核心组件，无需修改业务代码。
- 提供可复现的测试、质量门禁、容器构建和发布流程。

## 1.4 非目标

v1.0 不实现：

- HTTP/SSE/Streamable HTTP MCP Transport。
- 微服务、分布式任务队列和跨节点索引一致性。
- 在线多租户、RBAC 或公网 SaaS。
- CLIP 等图片向量与跨模态向量检索。
- 动态安装第三方 Python 插件。
- 跨 SQLite、Chroma、BM25 的强事务。

## 1.5 成功标准

- 新环境执行标准安装命令后，可完成示例文档摄取和查询。
- 相同文档重复摄取不会产生重复有效分块。
- MCP stdout 不出现非协议内容，标准 MCP 客户端可稳定调用。
- 切换兼容 Provider 只需修改配置。
- 黄金数据集上的 Recall@K、Hit Rate、MRR 和答案质量达到项目门禁。
- Docker 镜像以非 root 用户运行，数据重启后保留。

---

# 2. 核心特点

## 2.1 智能分块与上下文增强

- 先按 Markdown 标题、段落、列表和表格识别结构边界，再使用 RecursiveCharacterTextSplitter 处理超长节点。
- 允许可选的语义边界修正器合并过短块、拆分主题漂移块。
- 将文档标题、章节路径、页码、邻接摘要、图片描述等写入 Chunk 元数据。
- 检索文本可以包含增强前缀，但展示文本保留原始内容，避免向用户泄露内部提示模板。

## 2.2 混合检索与两段式排序

- BM25 与稠密检索并行召回。
- 使用 Reciprocal Rank Fusion（RRF）融合，不直接比较两类不可比的原始分数。
- 粗排阶段扩大候选集，精排阶段支持 Cross-Encoder 或 LLM Reranker。
- 排序结果保留各阶段分数，便于 Trace、调参和评估。

## 2.3 全链路可插拔

- 核心业务仅依赖端口接口，不依赖具体 SDK。
- 工厂负责创建 Provider，Composition Root 负责连接对象。
- 配置负责选择实现和参数，禁止业务层通过 `if provider == ...` 装配对象。
- 每类 Provider 必须通过共享契约测试。

## 2.4 Image-to-Text 多模态

- 图片由 Vision LLM 转换为可检索描述，不构建 CLIP 图片向量。
- 描述包含图片类型、关键实体、结构关系、可见文字和与所在章节的关系。
- 图片描述带有模型、提示模板版本和生成状态，支持缓存、重试和重建。

## 2.5 可观测性

- 摄取、查询、MCP、评估均生成 `trace_id`。
- 使用结构化 JSONL 记录 Span、耗时、输入摘要、候选数量和错误码。
- 敏感值与文档全文默认不写日志。
- Streamlit 提供系统纵览、数据浏览、摄取管理、追踪查看、评估面板。

## 2.6 评估体系

- 检索指标：Hit Rate、Recall@K、Precision@K、MRR、nDCG@K。
- 生成指标：Faithfulness、Answer Relevancy、Context Precision/Recall 等。
- 自定义指标无需模型即可在 CI 稳定执行；Ragas 作为可选外部评估 Provider。
- 评估报告保存配置快照和数据集版本，确保结果可比较。

## 2.7 面向学习

- 每个模块文档说明“为什么、怎么做、替代方案、常见错误”。
- 每个模块维护 `docs/interview/<module>.md`。
- 关键取舍使用 ADR，避免只记录最终结论。
- 示例优先展示项目自己的流程，再解释第三方库承担的局部能力。

---

# 3. 技术选型

## 3.1 基础技术栈

| 分类 | 选型 | 用途与约束 |
|---|---|---|
| 语言 | Python 3.12 | 全量类型标注，优先异步 I/O |
| 包管理 | uv + pyproject.toml | 锁定依赖，支持 optional dependency groups |
| 配置 | Pydantic Settings + YAML | 启动期严格校验、环境变量覆盖 |
| CLI | Typer | 摄取、查询、评估、索引维护 |
| ORM/迁移 | SQLAlchemy 2 + Alembic | SQLite 元数据与可演进 schema |
| 文档解析 | MarkItDown | PDF 转 Markdown；隔离在 Parser 适配器 |
| 文本切分 | LangChain RecursiveCharacterTextSplitter | 仅作为底层切分工具 |
| 向量库 | Chroma persistent client | 本地稠密检索 |
| 稀疏检索 | BM25 本地实现/轻量库 | 可序列化、可重建 |
| MCP | Python 官方 MCP SDK | 仅 stdio transport |
| Dashboard | Streamlit | 本地/受控网络可视化 |
| 日志 | 标准 logging + JSON Formatter | stdout 隔离，JSONL Trace |
| 测试 | pytest、pytest-asyncio、coverage | TDD 与分层测试 |
| 质量 | Ruff、mypy、pre-commit | 格式、静态检查与提交前门禁 |
| 容器 | Docker、Docker Compose | MCP 与 Dashboard profiles |

具体版本由 `uv.lock` 锁定；本文档不重复维护易过期的精确版本号。

## 3.2 RAG 核心流水线设计

### 3.2.1 摄取流水线

```mermaid
flowchart LR
    A["PDF"] --> B["MarkItDown Parser"]
    B --> C["Markdown AST/结构节点"]
    B --> D["图片资源"]
    D --> E["Vision 描述与缓存"]
    E --> F["上下文注入"]
    C --> F
    F --> G["结构感知分块"]
    G --> H["Chunk 增强"]
    H --> I["Embedding"]
    I --> J["Chroma Upsert"]
    H --> K["BM25 更新"]
    J --> L["SQLite 完成状态"]
    K --> L
```

摄取阶段状态：`PENDING → PARSING → ENRICHING → CHUNKING → INDEXING → COMPLETED`，任一步骤可进入 `FAILED`。状态变更与错误摘要写入 SQLite。

关键规则：

- `document_id` 稳定标识逻辑文档，`document_version_id` 标识内容版本。
- `content_hash` 使用 SHA-256；同内容、同流水线版本直接返回幂等结果。
- `chunk_id` 由文档版本、结构路径和块序号稳定生成。
- 原始文件、中间 Markdown、图片描述和索引分目录保存。
- Provider 调用设置并发上限、超时与重试，不允许无限重试。

### 3.2.2 查询流水线

```mermaid
flowchart LR
    A["Query"] --> B["Query Normalizer"]
    B --> C["BM25 Top-N"]
    B --> D["Dense Top-N"]
    C --> E["RRF Fusion"]
    D --> E
    E --> F["Deduplicate/Filter"]
    F --> G["Optional Reranker"]
    G --> H["Context Budgeter"]
    H --> I["Answer Generator"]
    I --> J["Answer + Citations + Trace ID"]
```

RRF 默认公式：

```text
score(d) = Σ 1 / (rrf_k + rank_i(d))
```

生成器必须只引用传入证据；答案结果至少包含 `answer`、`citations`、`evidence`、`trace_id` 和 `timings`。

### 3.2.3 端口接口

```python
class LLMProvider(Protocol):
    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

class EmbeddingProvider(Protocol):
    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...
    async def embed_query(self, text: str) -> list[float]: ...

class VisionProvider(Protocol):
    async def describe_image(self, image: ImageInput) -> ImageDescription: ...

class DocumentParser(Protocol):
    async def parse(self, source: Path) -> ParsedDocument: ...

class Chunker(Protocol):
    async def split(self, document: ParsedDocument) -> list[Chunk]: ...

class SparseRetriever(Protocol):
    async def search(self, query: str, top_k: int) -> list[ScoredChunk]: ...

class VectorStore(Protocol):
    async def upsert(self, chunks: Sequence[EmbeddedChunk]) -> UpsertResult: ...
    async def search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]: ...
    async def delete(self, document_version_id: str) -> None: ...

class Reranker(Protocol):
    async def rerank(
        self, query: str, chunks: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]: ...

class Evaluator(Protocol):
    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport: ...
```

## 3.3 MCP 服务设计

### 3.3.1 Transport 与进程约束

- 使用官方 Python MCP SDK 和 stdio transport。
- stdout 只能写协议消息；应用日志写 stderr，Trace 写 JSONL 文件。
- MCP 入口只负责参数校验、调用应用服务和结果映射，不实现 RAG 逻辑。
- 进程启动时完成配置校验和依赖装配；失败立即退出并向 stderr 输出安全错误。

### 3.3.2 Tools

| Tool | 默认 | 说明 |
|---|---:|---|
| `query_knowledge_base` | 开启 | 返回答案、引用、证据和 trace_id |
| `search_chunks` | 开启 | 仅检索，不调用答案生成模型 |
| `list_documents` | 开启 | 分页列出文档与摄取状态 |
| `get_document` | 开启 | 返回文档元数据和版本信息 |
| `ingest_document` | 关闭 | 创建摄取任务，受 `allow_write_tools` 控制 |
| `delete_document` | 关闭 | 墓碑删除，受 `allow_write_tools` 控制 |

Tool 返回值使用稳定 Schema；不得返回本机绝对路径、密钥或原始异常堆栈。

### 3.3.3 远程部署限制

stdio MCP 不是网络服务。服务器部署后，远程客户端应使用 SSH 包装命令，例如在客户端 MCP 配置中执行：

```text
ssh <server> docker compose -f <path>/compose.yaml run --rm -T mcp
```

SSH 必须采用密钥认证和最小权限账号。该方式只转发 stdin/stdout，不改变 MCP transport。

## 3.4 可插拔架构设计

### 3.4.1 依赖规则

```text
interfaces → application → domain/ports
adapters → domain/ports
infrastructure → domain/ports
domain/ports → Python 标准库与领域模型
```

反向依赖、循环依赖和领域层导入第三方 SDK 均视为架构违规。

### 3.4.2 工厂与 Composition Root

- 每类组件有独立工厂，例如 `EmbeddingFactory.create(settings)`。
- 工厂根据离散配置选择实现并校验实现专属参数。
- `bootstrap.build_container()` 是唯一的顶层装配入口。
- 测试可直接注入 Fake，不通过全局单例或 monkey patch 隐式替换依赖。

### 3.4.3 配置管理

- 默认配置：`settings.yaml`。
- 示例配置：`settings.example.yaml`。
- 密钥：环境变量，不提交仓库。
- 覆盖优先级：YAML < 环境变量 < CLI 参数。
- 配置对象不可变；一次请求内不热更新配置。
- Trace 与评估结果保存脱敏配置指纹。

## 3.5 可观测性与 Dashboard 设计

### 3.5.1 Trace 事件

每行一个 JSON 对象，至少包含：

```json
{
  "timestamp": "2026-07-13T10:00:00.000Z",
  "trace_id": "tr_xxx",
  "span_id": "sp_xxx",
  "parent_span_id": null,
  "pipeline": "query",
  "stage": "rrf_fusion",
  "status": "ok",
  "duration_ms": 12.4,
  "attributes": {"sparse_count": 30, "dense_count": 30, "output_count": 42}
}
```

日志策略：默认记录哈希、长度、数量和 ID，不记录密钥、完整 Prompt、完整文档或用户隐私文本。调试内容需要显式开启并有长度限制。

### 3.5.2 Dashboard 页面

| 页面 | 主要内容 |
|---|---|
| 系统纵览 | 文档数、Chunk 数、索引状态、失败任务、近期延迟 |
| 数据浏览 | 文档、版本、Chunk、元数据、图片描述 |
| Ingestion 管理 | 上传/路径摄取、任务状态、失败重试、索引重建 |
| 追踪查看 | Trace 列表、Span 时间线、检索候选和错误详情 |
| 评估面板 | 数据集管理、运行评估、指标对比、阈值状态 |

Dashboard 只能调用应用服务或只读仓储，不得直接操作 Chroma 内部结构。

## 3.6 多模态图片处理设计

1. Parser 输出图片文件、锚点、页码和相邻文本。
2. 使用图片内容哈希查询描述缓存。
3. 缓存未命中时调用 Vision Provider。
4. 描述结果通过结构化 Schema 校验并保存模型与提示版本。
5. 将描述以明确标记注入所在章节，例如 `[图片说明] ...`。
6. 图片失败时保留占位元数据，文本摄取继续；任务记录降级状态。

图片描述建议字段：`summary`、`visible_text`、`entities`、`relations`、`chart_insights`、`confidence_notes`。

---

# 4. 测试方案

## 4.1 TDD 理念

每个行为按以下顺序开发：

1. RED：写一个描述业务行为的失败测试并确认失败原因正确。
2. GREEN：编写最小实现使测试通过。
3. REFACTOR：消除重复、改善命名、收紧类型，保持测试通过。
4. DOC：更新模块说明、示例和面试题。

禁止先写大段实现后补“覆盖率测试”。Bug 修复必须先增加可复现的回归测试。

## 4.2 分层测试

| 层级 | 对象 | 外部依赖 | 目标 |
|---|---|---|---|
| 单元 | 领域模型、RRF、分块、预算器 | 无 | 快速验证纯逻辑 |
| 契约 | 所有 Provider | Fake/临时实现 | 保证可替换实现行为一致 |
| 组件 | SQLite、Chroma、BM25、JSONL | 临时目录 | 验证单个真实组件 |
| 集成 | 摄取/查询完整链路 | Fake 模型 | 验证跨模块协作 |
| MCP | stdio 子进程 | Fake 应用服务 | 验证协议和 stdout 纯净性 |
| Dashboard | 页面/服务绑定 | 测试仓储 | 冒烟与关键交互 |
| 质量 | 黄金数据集 | 固定索引/Fake 或外部模型 | 防止 RAG 效果回退 |
| 容器 | Docker/Compose | 本地容器 | 验证启动、卷和非 root |

## 4.3 测试数据策略

- `tests/fixtures` 保存小型、可公开、可确定解析的样本文档。
- `tests/golden` 保存问题、相关文档/Chunk、参考答案与标签。
- 测试不得依赖开发者个人路径和真实密钥。
- 时间、随机 ID、模型输出通过注入 Clock、ID Generator 和 Fake Provider 固定。
- 大型或版权受限文件不进入 Git。

## 4.4 RAG 质量评估

### 检索指标

- Hit Rate@K：前 K 个候选是否至少命中一个相关 Chunk。
- Recall@K：相关 Chunk 被召回的比例。
- MRR：首个相关结果排名倒数的均值。
- nDCG@K：支持多级相关性标签的排序质量。

### 生成指标

- Faithfulness：回答是否由上下文支持。
- Answer Relevancy：回答是否回应问题。
- Context Precision/Recall：上下文是否精确且充分。
- Citation Coverage：关键结论是否拥有有效引用。

### 门禁原则

- 主分支默认运行无外部模型的确定性指标。
- Ragas 和真实模型评估按计划或发布前执行。
- 阈值存放在版本化配置，不在测试代码中散落魔法数字。
- 指标下降超过容差必须附评估报告或 ADR 才能合并。

## 4.5 建议命令与门禁

```bash
uv sync --all-groups
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -m "not external" --cov=modular_rag --cov-report=term-missing
uv run pytest tests/quality -m quality
docker compose build
```

初始覆盖率门禁建议 80%，核心领域与融合算法不低于 95%。覆盖率不能替代行为质量。

---

# 5. 系统架构与模块设计

## 5.1 整体架构图

```mermaid
flowchart TB
    subgraph Entry["入口层"]
        MCP["MCP stdio"]
        CLI["Typer CLI"]
        UI["Streamlit Dashboard"]
    end
    subgraph App["应用层"]
        ING["Ingestion Service"]
        QRY["Query Service"]
        EVA["Evaluation Service"]
        OBS["Trace Service"]
    end
    subgraph Core["领域核心"]
        PIPE["Pipelines"]
        MODEL["Domain Models"]
        PORT["Ports"]
    end
    subgraph Adapter["适配器与基础设施"]
        PARSER["MarkItDown"]
        LLM["Model APIs"]
        VEC["Chroma"]
        SPARSE["BM25"]
        DB["SQLite"]
        TRACE["JSONL"]
        EVAL["Ragas/Custom"]
    end
    MCP --> QRY
    MCP --> ING
    CLI --> ING
    CLI --> QRY
    CLI --> EVA
    UI --> ING
    UI --> QRY
    UI --> EVA
    UI --> OBS
    ING --> PIPE
    QRY --> PIPE
    EVA --> PIPE
    PIPE --> MODEL
    PIPE --> PORT
    PORT --> PARSER
    PORT --> LLM
    PORT --> VEC
    PORT --> SPARSE
    PORT --> DB
    PORT --> TRACE
    PORT --> EVAL
```

## 5.2 完整目录结构树

```text
project/
├── pyproject.toml
├── uv.lock
├── README.md
├── LICENSE
├── settings.yaml
├── settings.example.yaml
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── Makefile
├── Dockerfile
├── compose.yaml
├── src/
│   └── modular_rag/
│       ├── __init__.py
│       ├── bootstrap.py
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── documents.py
│       │   ├── chunks.py
│       │   ├── queries.py
│       │   ├── evaluations.py
│       │   ├── traces.py
│       │   ├── errors.py
│       │   └── ids.py
│       ├── ports/
│       │   ├── __init__.py
│       │   ├── models.py
│       │   ├── parsing.py
│       │   ├── chunking.py
│       │   ├── retrieval.py
│       │   ├── reranking.py
│       │   ├── repositories.py
│       │   ├── tracing.py
│       │   └── evaluation.py
│       ├── application/
│       │   ├── __init__.py
│       │   ├── ingestion/
│       │   │   ├── service.py
│       │   │   ├── pipeline.py
│       │   │   ├── commands.py
│       │   │   └── results.py
│       │   ├── query/
│       │   │   ├── service.py
│       │   │   ├── pipeline.py
│       │   │   ├── fusion.py
│       │   │   ├── budgeting.py
│       │   │   └── citations.py
│       │   ├── evaluation/
│       │   │   ├── service.py
│       │   │   └── metrics.py
│       │   └── observability/
│       │       ├── service.py
│       │       └── context.py
│       ├── adapters/
│       │   ├── parsers/
│       │   │   └── markitdown_parser.py
│       │   ├── chunkers/
│       │   │   ├── markdown_chunker.py
│       │   │   └── semantic_refiner.py
│       │   ├── models/
│       │   │   ├── openai_compatible_llm.py
│       │   │   ├── openai_compatible_embedding.py
│       │   │   └── openai_compatible_vision.py
│       │   ├── vectorstores/
│       │   │   └── chroma_store.py
│       │   ├── sparse_retrievers/
│       │   │   └── bm25_retriever.py
│       │   ├── rerankers/
│       │   │   ├── cross_encoder.py
│       │   │   └── llm_reranker.py
│       │   ├── evaluators/
│       │   │   ├── custom_evaluator.py
│       │   │   └── ragas_evaluator.py
│       │   └── persistence/
│       │       ├── database.py
│       │       ├── models.py
│       │       ├── document_repository.py
│       │       ├── job_repository.py
│       │       └── evaluation_repository.py
│       ├── infrastructure/
│       │   ├── config/
│       │   │   ├── schema.py
│       │   │   └── loader.py
│       │   ├── factories/
│       │   │   ├── model_factory.py
│       │   │   ├── retrieval_factory.py
│       │   │   └── evaluation_factory.py
│       │   ├── logging/
│       │   │   ├── setup.py
│       │   │   ├── redaction.py
│       │   │   └── jsonl_trace.py
│       │   └── migrations/
│       │       ├── env.py
│       │       └── versions/
│       └── interfaces/
│           ├── mcp/
│           │   ├── server.py
│           │   ├── tools.py
│           │   └── schemas.py
│           ├── cli/
│           │   ├── app.py
│           │   ├── ingest.py
│           │   ├── query.py
│           │   ├── evaluate.py
│           │   └── index.py
│           └── dashboard/
│               ├── app.py
│               ├── services.py
│               └── pages/
│                   ├── overview.py
│                   ├── data_browser.py
│                   ├── ingestion.py
│                   ├── traces.py
│                   └── evaluation.py
├── tests/
│   ├── unit/
│   ├── contract/
│   ├── component/
│   ├── integration/
│   ├── mcp/
│   ├── dashboard/
│   ├── quality/
│   ├── fixtures/
│   ├── golden/
│   └── fakes/
├── docs/
│   ├── dev-spec.md
│   ├── architecture/
│   ├── guides/
│   ├── modules/
│   ├── interview/
│   ├── adr/
│   └── plans/
├── scripts/
│   ├── smoke_mcp.py
│   ├── build_golden_set.py
│   └── verify_release.sh
└── data/
    ├── raw/
    ├── markdown/
    ├── images/
    ├── indexes/
    │   ├── chroma/
    │   └── bm25/
    ├── traces/
    └── sqlite/
```

## 5.3 模块职责说明表

| 模块 | 职责 | 禁止事项 |
|---|---|---|
| `domain` | 领域实体、值对象、稳定错误 | 导入 SDK、访问文件或数据库 |
| `ports` | 定义外部能力契约 | 包含具体实现与装配逻辑 |
| `application.ingestion` | 编排摄取、幂等、状态和补偿 | 直接调用 Chroma/SQLite SDK |
| `application.query` | 召回、融合、重排、预算、生成 | 依赖入口层对象 |
| `application.evaluation` | 数据集、指标、报告编排 | 将阈值写死在算法中 |
| `application.observability` | Trace 生命周期与上下文传播 | 输出敏感全文 |
| `adapters.parsers` | 文档解析和资源提取 | 承担业务状态管理 |
| `adapters.chunkers` | 结构切分和语义修正 | 写入索引 |
| `adapters.models` | 模型协议转换、超时、重试 | 泄露 SDK 异常 |
| `adapters.vectorstores` | 稠密索引 CRUD | 决定融合策略 |
| `adapters.sparse_retrievers` | BM25 索引与搜索 | 生成答案 |
| `adapters.rerankers` | 候选精排 | 修改原始 Chunk |
| `adapters.persistence` | SQLite 仓储实现 | 包含 UI/MCP 逻辑 |
| `infrastructure.config` | 配置解析、覆盖、校验 | 保存明文密钥 |
| `infrastructure.factories` | Provider 创建 | 承担业务流程 |
| `infrastructure.logging` | JSONL、脱敏、stdio 隔离 | 向 MCP stdout 写日志 |
| `interfaces.mcp` | Tool Schema 与调用映射 | 实现 RAG 算法 |
| `interfaces.cli` | 运维和开发命令 | 绕过应用服务写存储 |
| `interfaces.dashboard` | 可视化和人工操作 | 直接改 Chroma 内部数据 |
| `bootstrap` | 唯一 Composition Root | 成为全局服务定位器 |

## 5.4 数据流说明

### 摄取一致性

1. SQLite 创建任务并保存内容哈希。
2. 生成中间产物和 Chunk。
3. Chroma upsert 成功后记录 dense 状态。
4. BM25 快照原子替换成功后记录 sparse 状态。
5. 两路完成才将版本标为 active。
6. 中途失败保留任务和已完成步骤，重试从安全检查点继续。

### 查询一致性

查询只读取 active 文档版本。候选通过 `chunk_id` 去重；若某索引暂时不可用，可按配置选择快速失败或降级为单路检索，并在响应和 Trace 标记 `degraded=true`。

### 删除一致性

先在 SQLite 标记 tombstone，使查询立即不可见；随后清理 Chroma、BM25 与中间产物。清理失败进入补偿队列（SQLite 表），不得静默忽略。

## 5.5 配置驱动设计实例

```yaml
app:
  environment: local
  data_dir: ./data

models:
  llm:
    provider: openai_compatible
    base_url: ${RAG_LLM_BASE_URL}
    api_key: ${RAG_LLM_API_KEY}
    model: ${RAG_LLM_MODEL}
    timeout_seconds: 60
    max_retries: 2
  embedding:
    provider: openai_compatible
    base_url: ${RAG_EMBEDDING_BASE_URL}
    api_key: ${RAG_EMBEDDING_API_KEY}
    model: ${RAG_EMBEDDING_MODEL}
    batch_size: 32
  vision:
    provider: openai_compatible
    base_url: ${RAG_VISION_BASE_URL}
    api_key: ${RAG_VISION_API_KEY}
    model: ${RAG_VISION_MODEL}

ingestion:
  parser: markitdown
  chunker:
    provider: markdown_semantic
    chunk_size: 800
    chunk_overlap: 120
    min_chunk_size: 120
  image_to_text:
    enabled: true
    prompt_version: v1
    max_concurrency: 2

retrieval:
  sparse:
    provider: bm25
    top_k: 30
  dense:
    provider: chroma
    collection: knowledge
    top_k: 30
  fusion:
    provider: rrf
    rrf_k: 60
  reranker:
    provider: cross_encoder
    top_k: 8
  context:
    max_chunks: 8
    max_tokens: 6000

observability:
  trace_enabled: true
  trace_path: ./data/traces/events.jsonl
  log_sink: stderr
  include_content: false

mcp:
  transport: stdio
  allow_write_tools: false

dashboard:
  host: 0.0.0.0
  port: 8501

evaluation:
  provider: custom
  thresholds:
    hit_rate_at_5: 0.80
    mrr: 0.65
```

## 5.6 开发与编码规则

- 公共函数、方法和数据结构必须有类型标注。
- 领域对象优先使用不可变 dataclass/Pydantic model。
- I/O 边界使用 async；CPU 密集型推理不得阻塞事件循环。
- 函数保持单一职责；业务判断不得散落在入口和适配器。
- 使用领域错误码，不以异常文本作为程序逻辑条件。
- 所有外部调用必须设置超时；批量操作必须有并发上限。
- 不使用未受控全局单例；依赖从 Composition Root 注入。
- 新增 Provider 必须同时提供配置 Schema、工厂注册、契约测试和文档。

---

# 6. 项目排期

## 6.1 阶段执行约定

以下 A–Z 为依赖有序的 26 个阶段。每阶段的“文件”是预计新增或修改清单；实际路径变化必须同步更新本文档。每阶段至少产生一个可运行测试和一个文档增量。

### Phase A：工程基线

- **目的：** 建立可安装、可检查、可测试的 Python 工程。
- **子任务：** 初始化 pyproject、uv、Ruff、mypy、pytest、pre-commit 与 `src` 布局。
- **文件：** `pyproject.toml`、`.pre-commit-config.yaml`、`src/modular_rag/__init__.py`、`tests/unit/test_package.py`、`Makefile`。
- **类/函数：** `modular_rag.__version__`；无业务类。
- **验收标准：** `uv sync`、lint、type check、最小测试全部通过。
- **测试方法：** `uv run pytest tests/unit/test_package.py -v`；运行完整质量命令。

### Phase B：配置系统

- **目的：** 实现 YAML、环境变量和 CLI 覆盖及启动期校验。
- **子任务：** 定义分层 Settings、`${VAR}` 解析、路径归一化和配置指纹。
- **文件：** `settings.example.yaml`、`src/modular_rag/infrastructure/config/schema.py`、`loader.py`、`tests/unit/config/test_loader.py`。
- **类/函数：** `AppSettings`、`ModelSettings`、`load_settings()`、`resolve_env_refs()`、`settings_fingerprint()`。
- **验收标准：** 缺少必需模型配置时错误明确；密钥不出现在 repr 与指纹中。
- **测试方法：** 单元测试覆盖优先级、缺失变量、错误类型和脱敏。

### Phase C：领域模型与错误

- **目的：** 固化跨模块共享的业务语言和稳定错误码。
- **子任务：** 定义 Document、Chunk、Query、Evidence、Trace、Evaluation 数据模型。
- **文件：** `src/modular_rag/domain/*.py`、`tests/unit/domain/`。
- **类/函数：** `Document`、`DocumentVersion`、`Chunk`、`QueryRequest`、`QueryResult`、`DomainError`、`new_id()`。
- **验收标准：** 模型不可变、校验明确、序列化稳定；错误携带 code 和 safe_message。
- **测试方法：** 边界值、非法状态转换、序列化往返测试。

### Phase D：端口契约与 Fakes

- **目的：** 建立所有可插拔组件的稳定接口。
- **子任务：** 定义模型、解析、检索、重排、仓储、追踪、评估端口及测试 Fakes。
- **文件：** `src/modular_rag/ports/*.py`、`tests/fakes/*.py`、`tests/contract/`。
- **类/函数：** `LLMProvider`、`EmbeddingProvider`、`VisionProvider`、`VectorStore`、`SparseRetriever`、`Reranker`、`Evaluator`。
- **验收标准：** 业务层只依赖端口；Fake 可确定性模拟成功、超时和失败。
- **测试方法：** mypy 协议检查与共享契约测试。

### Phase E：SQLite 持久化

- **目的：** 持久化文档、版本、摄取任务、补偿任务与评估记录。
- **子任务：** 建模、迁移、仓储、事务边界和临时数据库测试。
- **文件：** `adapters/persistence/*.py`、`infrastructure/migrations/`、`tests/component/persistence/`。
- **类/函数：** `Database`、`DocumentRepository`、`JobRepository`、`EvaluationRepository`、`create_schema()`。
- **验收标准：** WAL、外键和 busy timeout 正确配置；并发状态更新可检测冲突。
- **测试方法：** 临时 SQLite 的 CRUD、回滚、迁移升级和并发测试。

### Phase F：Trace 与日志隔离

- **目的：** 建立 JSONL 全链路追踪并保护 MCP stdout。
- **子任务：** TraceContext、Span、JSONL Writer、脱敏器和 stderr logging。
- **文件：** `infrastructure/logging/*.py`、`application/observability/*.py`、`tests/component/test_jsonl_trace.py`。
- **类/函数：** `TraceContext`、`TraceService`、`JsonlTraceWriter`、`redact()`、`configure_logging()`。
- **验收标准：** 每行合法 JSON；父子 Span 正确；敏感字段被脱敏。
- **测试方法：** 临时文件并发写入、异常 Span、stdout 捕获测试。

### Phase G：MarkItDown 文档解析

- **目的：** 将 PDF 转成标准化 Markdown 与资源清单。
- **子任务：** 封装 MarkItDown、标准化元数据、提取图片锚点、转换异常。
- **文件：** `adapters/parsers/markitdown_parser.py`、`tests/component/parsers/`、`tests/fixtures/sample.pdf`。
- **类/函数：** `MarkItDownParser`、`parse()`、`extract_assets()`、`normalize_markdown()`。
- **验收标准：** 示例 PDF 稳定产生 Markdown、页码/章节和图片资源。
- **测试方法：** 黄金文件断言、损坏 PDF 和不支持格式测试。

### Phase H：图片描述与缓存

- **目的：** 用 Vision LLM 将图片转换为可检索文本并避免重复调用。
- **子任务：** Vision 适配器、结构化 Prompt、内容哈希缓存、失败降级。
- **文件：** `adapters/models/openai_compatible_vision.py`、`application/ingestion/image_enrichment.py`、`tests/contract/test_vision_provider.py`。
- **类/函数：** `OpenAICompatibleVision`、`ImageDescriptionCache`、`describe_image()`、`enrich_images()`。
- **验收标准：** 相同图片/提示版本命中缓存；失败不阻断纯文本摄取。
- **测试方法：** Fake Vision 的缓存命中、超时、非法 Schema、并发上限测试。

### Phase I：结构感知智能分块

- **目的：** 生成语义与结构边界合理、可追溯的 Chunk。
- **子任务：** Markdown 节点切分、递归兜底、过短合并、邻接上下文增强。
- **文件：** `adapters/chunkers/markdown_chunker.py`、`semantic_refiner.py`、`tests/unit/chunkers/`。
- **类/函数：** `MarkdownChunker`、`SemanticRefiner`、`split_sections()`、`merge_small_chunks()`、`build_context_prefix()`。
- **验收标准：** Chunk 不跨越不合理标题边界；ID 稳定；大小满足配置或有可解释例外。
- **测试方法：** 表驱动测试覆盖标题、表格、列表、超长段落、图片说明。

### Phase J：模型适配器与调用策略

- **目的：** 接入用户提供的 OpenAI-compatible 模型地址。
- **子任务：** LLM/Embedding 客户端、超时、重试、批处理和异常映射。
- **文件：** `adapters/models/openai_compatible_llm.py`、`openai_compatible_embedding.py`、`tests/contract/test_model_providers.py`。
- **类/函数：** `OpenAICompatibleLLM`、`OpenAICompatibleEmbedding`、`generate()`、`embed_documents()`、`embed_query()`。
- **验收标准：** 地址与模型名全由配置提供；临时错误有界重试；日志无密钥。
- **测试方法：** Stub HTTP transport 测试成功、限流、超时、维度不一致和批量拆分。

### Phase K：Chroma 稠密索引

- **目的：** 持久化稠密向量并支持过滤、查询和删除。
- **子任务：** Collection 管理、upsert、search、delete、维度/模型指纹校验。
- **文件：** `adapters/vectorstores/chroma_store.py`、`tests/component/vectorstores/`。
- **类/函数：** `ChromaVectorStore`、`upsert()`、`search()`、`delete()`、`validate_collection()`。
- **验收标准：** 重启后数据存在；重复 upsert 不重复；不兼容模型指纹快速失败。
- **测试方法：** 临时 Chroma 目录执行 CRUD、过滤和持久化测试。

### Phase L：BM25 稀疏索引

- **目的：** 提供轻量、可持久化、可重建的关键词检索。
- **子任务：** 分词规范、索引构建、原子快照、查询、删除/重建。
- **文件：** `adapters/sparse_retrievers/bm25_retriever.py`、`tests/component/sparse/`。
- **类/函数：** `BM25Retriever`、`tokenize()`、`rebuild()`、`save_snapshot()`、`search()`。
- **验收标准：** 快照损坏可检测；同语料结果稳定；中文分词策略有文档说明。
- **测试方法：** 固定语料排名断言、重启加载、原子替换和损坏恢复测试。

### Phase M：RRF 融合与去重

- **目的：** 将双路候选转换为统一、可解释的粗排结果。
- **子任务：** RRF 计算、chunk_id 去重、来源分数保留、元数据过滤。
- **文件：** `application/query/fusion.py`、`tests/unit/query/test_fusion.py`。
- **类/函数：** `RRFFusion`、`fuse()`、`deduplicate_candidates()`。
- **验收标准：** 公式与手算结果一致；单路缺失可按配置降级；排序确定。
- **测试方法：** 表驱动测试覆盖并列、重复、空结果和不同 top_k。

### Phase N：Cross-Encoder 与 LLM 重排

- **目的：** 支持可切换的精排实现和禁用模式。
- **子任务：** 两个 Reranker 适配器、批处理、结构化 LLM 输出和回退策略。
- **文件：** `adapters/rerankers/cross_encoder.py`、`llm_reranker.py`、`tests/contract/test_rerankers.py`。
- **类/函数：** `CrossEncoderReranker`、`LLMReranker`、`rerank()`、`parse_ranking()`。
- **验收标准：** 输出只包含输入候选且不重复；失败策略受配置控制。
- **测试方法：** 共享契约、非法 LLM 排名、超长候选和批量测试。

### Phase O：上下文预算与引用

- **目的：** 在模型上下文限制内组织证据并生成稳定引用。
- **子任务：** Token 预算、冗余裁剪、引用标签、引用有效性检查。
- **文件：** `application/query/budgeting.py`、`citations.py`、`tests/unit/query/test_budgeting.py`。
- **类/函数：** `ContextBudgeter`、`CitationBuilder`、`fit()`、`build_prompt_context()`、`validate_citations()`。
- **验收标准：** 不超过预算；引用可映射到文档、页码和 Chunk；无证据时不编造引用。
- **测试方法：** 极小预算、重复证据、多文档和 Unicode token 估算测试。

### Phase P：查询应用服务

- **目的：** 串联召回、融合、重排、生成和追踪。
- **子任务：** QueryPipeline、QueryService、降级策略和结果 Schema。
- **文件：** `application/query/pipeline.py`、`service.py`、`tests/integration/test_query_pipeline.py`。
- **类/函数：** `QueryPipeline`、`QueryService`、`query()`、`search_only()`。
- **验收标准：** Fake 端到端结果含答案、证据、引用、分数、trace_id；错误稳定映射。
- **测试方法：** 完整成功、无结果、单路降级、重排失败和生成超时集成测试。

### Phase Q：摄取应用服务

- **目的：** 串联解析、增强、分块、双索引与状态补偿。
- **子任务：** IngestionPipeline、幂等、检查点、重试、删除和重建。
- **文件：** `application/ingestion/pipeline.py`、`service.py`、`commands.py`、`tests/integration/test_ingestion_pipeline.py`。
- **类/函数：** `IngestionPipeline`、`IngestionService`、`ingest()`、`retry()`、`delete()`、`rebuild_indexes()`。
- **验收标准：** 重复摄取幂等；部分失败可恢复；active 版本切换原子可见。
- **测试方法：** 故障注入覆盖各检查点、重复任务、版本更新和墓碑删除。

### Phase R：MCP stdio 服务

- **目的：** 将应用服务安全暴露为 MCP tools。
- **子任务：** Tool Schema、只读工具、受控写工具、错误映射和启动入口。
- **文件：** `interfaces/mcp/server.py`、`tools.py`、`schemas.py`、`tests/mcp/test_stdio_server.py`。
- **类/函数：** `create_mcp_server()`、`register_tools()`、`query_knowledge_base()`、`ingest_document()`。
- **验收标准：** 官方客户端可调用；写工具默认禁用；stdout 零日志污染。
- **测试方法：** 子进程发送 MCP 请求，解析响应并分别捕获 stdout/stderr。

### Phase S：CLI

- **目的：** 提供开发、运维和无 UI 场景的统一命令入口。
- **子任务：** ingest、query、evaluate、documents、rebuild-index、config-check 命令。
- **文件：** `interfaces/cli/*.py`、`tests/integration/cli/`。
- **类/函数：** `app`、`ingest_command()`、`query_command()`、`evaluate_command()`、`rebuild_index_command()`。
- **验收标准：** 帮助文本完整；退出码稳定；支持机器可读 JSON 输出。
- **测试方法：** Typer CliRunner 测试成功、参数错误和应用服务失败。

### Phase T：Streamlit Dashboard

- **目的：** 提供五页面本地可观测与管理界面。
- **子任务：** 总览、数据浏览、摄取、Trace、评估页面及共享服务层。
- **文件：** `interfaces/dashboard/app.py`、`services.py`、`pages/*.py`、`tests/dashboard/`。
- **类/函数：** `DashboardService`、`render_overview()`、`render_data_browser()`、`render_ingestion()`、`render_traces()`、`render_evaluation()`。
- **验收标准：** 五页面可加载；危险操作二次确认；页面不直连具体适配器。
- **测试方法：** Streamlit AppTest/冒烟测试与服务层单元测试。

### Phase U：自定义检索指标

- **目的：** 建立无需外部模型的稳定质量回归。
- **子任务：** 黄金数据集 Schema、Hit Rate、Recall、MRR、nDCG 和报告。
- **文件：** `application/evaluation/metrics.py`、`adapters/evaluators/custom_evaluator.py`、`tests/quality/`、`tests/golden/`。
- **类/函数：** `GoldenDataset`、`CustomEvaluator`、`hit_rate_at_k()`、`recall_at_k()`、`mrr()`、`ndcg_at_k()`。
- **验收标准：** 指标与手算样例一致；报告包含配置和数据集指纹。
- **测试方法：** 数学单元测试、固定语料质量回归和阈值失败测试。

### Phase V：Ragas 评估适配器

- **目的：** 为生成质量提供可选的模型型评估能力。
- **子任务：** Ragas 数据转换、指标选择、费用/调用统计和错误隔离。
- **文件：** `adapters/evaluators/ragas_evaluator.py`、`tests/contract/test_evaluators.py`、`tests/external/test_ragas.py`。
- **类/函数：** `RagasEvaluator`、`to_ragas_dataset()`、`evaluate()`。
- **验收标准：** 未安装 optional extra 时提示清晰；结果统一映射为 EvaluationReport。
- **测试方法：** Fake Ragas 契约测试；真实测试标记 `external`。

### Phase W：评估管理与面板联动

- **目的：** 可创建数据集、执行评估、比较运行和展示门禁。
- **子任务：** EvaluationService、结果仓储、CLI/Dashboard 联动和基线比较。
- **文件：** `application/evaluation/service.py`、`adapters/persistence/evaluation_repository.py`、相关 CLI/Dashboard 文件。
- **类/函数：** `EvaluationService`、`run_evaluation()`、`compare_runs()`、`check_thresholds()`。
- **验收标准：** 可重放同配置评估；报告显示提升、下降和阈值状态。
- **测试方法：** 服务集成测试、SQLite 结果测试、Dashboard 冒烟测试。

### Phase X：技术文档与面试题

- **目的：** 形成与代码结构同构的学习资料。
- **子任务：** 架构、摄取、检索、MCP、可观测、评估文档及高频题。
- **文件：** `docs/architecture/`、`docs/modules/`、`docs/interview/`、`docs/guides/`、`README.md`。
- **类/函数：** 不新增业务类；文档引用实际公共 API。
- **验收标准：** 每个核心模块都有原理、流程、取舍、常见坑、面试题和运行示例。
- **测试方法：** 链接检查、命令片段抽样执行、文档路径/符号自动校验。

### Phase Y：Docker Compose 部署

- **目的：** 在服务器以可复现、持久化、最小权限方式运行。
- **子任务：** 多阶段 Dockerfile、mcp/dashboard profiles、健康检查、卷和 SSH 使用指南。
- **文件：** `Dockerfile`、`compose.yaml`、`.dockerignore`、`docs/guides/deployment.md`、`tests/container/`。
- **类/函数：** 容器入口 `mcp_main()`、`dashboard_main()`。
- **验收标准：** 非 root；镜像无密钥；重启数据保留；MCP 可经 `compose run -T` 调用。
- **测试方法：** `docker compose build`、profile 启动、卷持久化、stdio 冒烟和 Dashboard 健康检查。

### Phase Z：安全、性能与发布验收

- **目的：** 完成 v1.0 的最终质量门禁和发布资产。
- **子任务：** 威胁检查、依赖审计、基准测试、故障恢复演练、发布清单。
- **文件：** `scripts/verify_release.sh`、`docs/guides/security.md`、`docs/guides/operations.md`、`CHANGELOG.md`。
- **类/函数：** `run_benchmark()`、`verify_release()` 或等价脚本入口。
- **验收标准：** 全部门禁通过；无高危依赖；备份恢复成功；已知限制明确记录。
- **测试方法：** 完整 CI、容器冒烟、质量评估、性能基线、故障注入和手工 UAT。

## 6.2 依赖关系与里程碑

| 里程碑 | 阶段 | 可交付能力 |
|---|---|---|
| M1 工程骨架 | A–D | 可配置、可测试、端口清晰的空心架构 |
| M2 摄取基础 | E–I | PDF、图片描述、智能分块、Trace 与 SQLite |
| M3 双路检索 | J–M | 模型、Chroma、BM25 与 RRF |
| M4 完整问答 | N–Q | 重排、引用、查询和可靠摄取服务 |
| M5 产品入口 | R–T | MCP、CLI 与五页 Dashboard |
| M6 质量体系 | U–W | 自定义指标、Ragas 与对比面板 |
| M7 发布 | X–Z | 教学文档、容器部署和发布验收 |

## 6.3 进度跟踪表

状态取值：`未开始 / 进行中 / 阻塞 / 待验收 / 已完成`。

| 阶段 | 名称 | 状态 | 负责人 | 计划开始 | 计划完成 | 实际完成 | 阻塞/备注 |
|---|---|---|---|---|---|---|---|
| A | 工程基线 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 1 test passed；Ruff、mypy 通过 |
| B | 配置系统 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 6 tests passed；三级覆盖、脱敏指纹、错误映射 |
| C | 领域模型与错误 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 不可变模型、稳定/随机 ID、错误码与边界校验 |
| D | 端口契约与 Fakes | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 8 类端口、确定性 Fakes、8 个契约测试 |
| E | SQLite 持久化 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | WAL/外键/超时、文档仓储、任务乐观锁、迁移基线 |
| F | Trace 与日志隔离 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | JSONL、递归脱敏、TraceService、stderr 隔离 |
| G | MarkItDown 文档解析 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | MarkItDown 封装、Markdown 标准化、PyMuPDF 图片提取 |
| H | 图片描述与缓存 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 内容哈希缓存、并发限制、失败降级、结构化描述 |
| I | 结构感知智能分块 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 标题边界、递归兜底、短块修正、稳定 ID 与检索前缀 |
| J | 模型适配器 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | OpenAI-compatible LLM/Embedding、批处理、维度校验与有界重试 |
| K | Chroma 稠密索引 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | PersistentClient、幂等 upsert、过滤删除与 Embedding 指纹 |
| L | BM25 稀疏索引 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | BM25、英中分词、原子快照、校验恢复与版本删除 |
| M | RRF 融合 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | RRF 手算、跨路去重、确定性排序与空路降级 |
| N | 双模式重排 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | Cross-Encoder 批处理、LLM 结构化排名与失败回退 |
| O | 上下文预算与引用 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 中英混合 token 估算、去重裁剪、稳定引用与有效性校验 |
| P | 查询应用服务 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 并发双路召回、融合重排、引用生成、超时与单路降级 |
| Q | 摄取应用服务 | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 内容哈希幂等、阶段检查点、active 版本切换、删除与索引重建 |
| R | MCP stdio | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 官方 SDK 稳定版、结构化工具、写操作默认关闭与子进程协议测试 |
| S | CLI | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 六类运维命令、JSON 输出、稳定退出码与依赖注入测试 |
| T | Dashboard | 已完成 | Codex | 2026-07-13 | 2026-07-13 | 2026-07-13 | 五页 Streamlit 导航、工业台账视觉系统、视图端口与 AppTest |
| U | 自定义检索指标 | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | 黄金 JSONL、Hit Rate、Recall、MRR、nDCG 与双指纹报告 |
| V | Ragas | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | optional extra、当前单轮 Schema、统一报告、费用字段与错误隔离 |
| W | 评估管理 | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | SQLite 报告、同指纹比较、配置阈值门禁、CLI/Dashboard 联动与二次确认 |
| X | 文档与面试题 | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | 83 tests passed；组合根、架构/数据流/配置/运维文档完成 |
| Y | Docker Compose | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | 88 tests passed；非 root 镜像、双 profile、健康检查与持久化冒烟通过 |
| Z | 发布验收 | 已完成 | Codex | 2026-07-14 | 2026-07-14 | 2026-07-14 | 93 tests、88.15% coverage；依赖审计零漏洞；备份、基准、MCP/Dashboard 容器冒烟通过 |

## 6.4 Definition of Done

任何阶段只有同时满足以下条件才能标记“已完成”：

- 需求与接口已在本文档或 ADR 中明确。
- 先写失败测试，测试覆盖正常、边界和失败路径。
- Ruff、mypy、相关 pytest 与完整回归通过。
- 无密钥、模型地址、个人绝对路径或大文件进入 Git。
- Trace 和错误处理满足隐私与 stdio 约束。
- 模块文档、示例和面试题已同步更新。
- 验收标准由非实现者或自动化门禁确认。

---

## 附录 A：建议 ADR 列表

- ADR-001：采用模块化单体与端口适配器。
- ADR-002：使用 Image-to-Text 而非 CLIP 多模态向量。
- ADR-003：使用 BM25 + Dense + RRF。
- ADR-004：SQLite/Chroma/BM25 最终一致性策略。
- ADR-005：stdio MCP 的日志隔离与远程 SSH 包装。
- ADR-006：自研编排与 LangChain 的使用边界。

## 附录 B：首批面试题主题

- RAG 分块大小与召回/上下文成本如何权衡？
- BM25 与向量检索各自擅长什么，为什么需要 RRF？
- Cross-Encoder 为什么适合重排而不适合大规模初始召回？
- 如何保证多存储摄取过程的幂等性和最终一致性？
- Python Protocol、ABC 和工厂模式在可插拔架构中的取舍是什么？
- stdio MCP 为什么不能向 stdout 打日志？
- 如何设计离线 RAG 评估，避免模型评估器造成不可复现？
- 图片转文本相对 CLIP 的优势、损失和适用边界是什么？
