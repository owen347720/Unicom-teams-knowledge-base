# Modular RAG MCP System Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 构建一个本地优先、模块化、可插拔且通过 stdio MCP 暴露的完整 RAG 系统。

**Architecture:** 使用模块化单体与端口适配器架构，MCP、CLI、Streamlit 共用应用服务，核心业务只依赖领域模型和端口。SQLite 保存业务状态，Chroma 与 BM25 分别承担稠密和稀疏检索，通过任务检查点实现最终一致性。

**Tech Stack:** Python 3.12、uv、Pydantic Settings、SQLAlchemy/Alembic、MarkItDown、LangChain Text Splitter、Chroma、BM25、官方 MCP Python SDK、Streamlit、pytest、Ruff、mypy、Docker Compose。

---

## 执行规则

- 以 `docs/dev-spec.md` 的 A–Z 阶段为唯一范围清单。
- 严格按顺序执行，除非依赖图明确允许并行。
- 每个行为都执行“失败测试 → 确认失败 → 最小实现 → 确认通过 → 重构 → 文档 → 提交”。
- 默认测试不得访问真实模型；使用 `tests/fakes` 或 Stub Transport。
- 每完成一个 Phase 创建一个原子提交，提交信息使用 `feat:`、`test:`、`docs:`、`chore:`。

### Task 1：完成工程骨架与配置（Phase A–B）

**Files:**
- Create: `pyproject.toml`
- Create: `.pre-commit-config.yaml`
- Create: `settings.example.yaml`
- Create: `src/modular_rag/__init__.py`
- Create: `src/modular_rag/infrastructure/config/schema.py`
- Create: `src/modular_rag/infrastructure/config/loader.py`
- Test: `tests/unit/test_package.py`
- Test: `tests/unit/config/test_loader.py`

**Step 1: 写失败测试**

测试包版本可读取、配置覆盖顺序正确、缺失环境变量失败且密钥不出现在 repr。

```python
def test_environment_overrides_yaml(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_LLM_MODEL", "model-from-env")
    settings = load_settings(tmp_path / "settings.yaml")
    assert settings.models.llm.model == "model-from-env"
```

**Step 2: 确认测试失败**

Run: `uv run pytest tests/unit/test_package.py tests/unit/config/test_loader.py -v`  
Expected: FAIL，原因是包或 `load_settings` 尚未定义。

**Step 3: 最小实现**

创建包、Pydantic Settings、YAML loader、环境变量引用解析和配置指纹。不要实现热更新或远程配置中心。

**Step 4: 验证**

Run: `uv run ruff check . && uv run mypy src && uv run pytest tests/unit -v`  
Expected: PASS。

**Step 5: 提交**

```bash
git add pyproject.toml .pre-commit-config.yaml settings.example.yaml src tests
git commit -m "chore: establish project and configuration baseline"
```

### Task 2：完成领域核心与端口（Phase C–D）

**Files:**
- Create: `src/modular_rag/domain/documents.py`
- Create: `src/modular_rag/domain/chunks.py`
- Create: `src/modular_rag/domain/queries.py`
- Create: `src/modular_rag/domain/evaluations.py`
- Create: `src/modular_rag/domain/traces.py`
- Create: `src/modular_rag/domain/errors.py`
- Create: `src/modular_rag/ports/*.py`
- Create: `tests/fakes/*.py`
- Test: `tests/unit/domain/`
- Test: `tests/contract/`

**Step 1: 写失败测试**

覆盖不可变模型、稳定 ID、错误码、序列化以及 Fake Provider 的成功/失败行为。

```python
async def test_fake_embedding_is_deterministic():
    provider = FakeEmbeddingProvider(dimensions=4)
    assert await provider.embed_query("same") == await provider.embed_query("same")
```

**Step 2: 确认测试失败**

Run: `uv run pytest tests/unit/domain tests/contract -v`  
Expected: FAIL，原因是领域模型与端口不存在。

**Step 3: 最小实现**

实现 Dev Spec 3.2.3 的 Protocol、不可变领域模型、`DomainError` 及确定性 Fakes。

**Step 4: 验证架构边界**

Run: `uv run mypy src tests/fakes && uv run pytest tests/unit/domain tests/contract -v`  
Expected: PASS；`domain` 与 `ports` 不导入第三方 SDK。

**Step 5: 提交**

```bash
git add src/modular_rag/domain src/modular_rag/ports tests/unit/domain tests/contract tests/fakes
git commit -m "feat: define domain models and provider ports"
```

### Task 3：完成持久化、Trace 与解析增强（Phase E–I）

**Files:**
- Create: `src/modular_rag/adapters/persistence/*.py`
- Create: `src/modular_rag/infrastructure/migrations/`
- Create: `src/modular_rag/infrastructure/logging/*.py`
- Create: `src/modular_rag/application/observability/*.py`
- Create: `src/modular_rag/adapters/parsers/markitdown_parser.py`
- Create: `src/modular_rag/application/ingestion/image_enrichment.py`
- Create: `src/modular_rag/adapters/chunkers/*.py`
- Test: `tests/component/persistence/`
- Test: `tests/component/parsers/`
- Test: `tests/unit/chunkers/`

**Step 1: 逐 Phase 写失败测试**

按 E、F、G、H、I 顺序分别增加测试；一次只让一个新行为处于 RED。

```python
def test_chunk_ids_are_stable(markdown_chunker, parsed_document):
    first = markdown_chunker.split(parsed_document)
    second = markdown_chunker.split(parsed_document)
    assert [item.id for item in first] == [item.id for item in second]
```

**Step 2: 确认每组测试失败**

Run: `uv run pytest tests/component/persistence tests/component/parsers tests/unit/chunkers -v`  
Expected: 当前 Phase 的测试先因缺少实现失败。

**Step 3: 逐 Phase 最小实现**

依次实现 SQLite 仓储、JSONL Trace、MarkItDown 适配器、图片描述缓存和结构感知分块。每个 Phase 单独提交，禁止一次性提交 E–I。

**Step 4: 验证**

Run: `uv run pytest tests/unit tests/component -m "not external" -v`  
Expected: PASS；捕获 stdout 时无应用日志。

**Step 5: 文档与提交**

每个 Phase 更新对应 `docs/modules/*.md` 与 `docs/interview/*.md`，使用 `feat: implement <component>` 提交。

### Task 4：完成模型、双索引与融合（Phase J–M）

**Files:**
- Create: `src/modular_rag/adapters/models/openai_compatible_llm.py`
- Create: `src/modular_rag/adapters/models/openai_compatible_embedding.py`
- Create: `src/modular_rag/adapters/vectorstores/chroma_store.py`
- Create: `src/modular_rag/adapters/sparse_retrievers/bm25_retriever.py`
- Create: `src/modular_rag/application/query/fusion.py`
- Test: `tests/contract/test_model_providers.py`
- Test: `tests/component/vectorstores/`
- Test: `tests/component/sparse/`
- Test: `tests/unit/query/test_fusion.py`

**Step 1: 写失败测试**

使用 Stub Transport 和临时目录测试模型异常映射、Chroma 幂等、BM25 持久化和 RRF 手算结果。

```python
def test_rrf_matches_hand_calculation():
    result = RRFFusion(rrf_k=60).fuse([sparse_results, dense_results])
    assert result[0].chunk_id == "shared-best"
```

**Step 2: 确认失败**

Run: `uv run pytest tests/contract/test_model_providers.py tests/component/vectorstores tests/component/sparse tests/unit/query/test_fusion.py -v`  
Expected: FAIL。

**Step 3: 逐 Phase 最小实现**

先完成模型适配器，再完成 Chroma、BM25，最后实现纯函数式 RRF。所有外部调用设置超时，索引写入使用稳定 chunk_id。

**Step 4: 验证**

Run: `uv run pytest tests/contract tests/component tests/unit/query -m "not external" -v`  
Expected: PASS，测试期间无真实网络请求。

**Step 5: 提交**

J、K、L、M 各自独立提交并同步模块文档。

### Task 5：完成重排、引用及两条应用流水线（Phase N–Q）

**Files:**
- Create: `src/modular_rag/adapters/rerankers/*.py`
- Create: `src/modular_rag/application/query/budgeting.py`
- Create: `src/modular_rag/application/query/citations.py`
- Create: `src/modular_rag/application/query/pipeline.py`
- Create: `src/modular_rag/application/query/service.py`
- Create: `src/modular_rag/application/ingestion/pipeline.py`
- Create: `src/modular_rag/application/ingestion/service.py`
- Test: `tests/contract/test_rerankers.py`
- Test: `tests/integration/test_query_pipeline.py`
- Test: `tests/integration/test_ingestion_pipeline.py`

**Step 1: 写失败测试**

覆盖重排输出约束、上下文预算、引用有效性、查询降级和摄取故障恢复。

```python
async def test_repeated_ingestion_is_idempotent(ingestion_service, sample_pdf):
    first = await ingestion_service.ingest(sample_pdf)
    second = await ingestion_service.ingest(sample_pdf)
    assert second.document_version_id == first.document_version_id
    assert second.created is False
```

**Step 2: 确认失败**

Run: `uv run pytest tests/contract/test_rerankers.py tests/integration/test_query_pipeline.py tests/integration/test_ingestion_pipeline.py -v`  
Expected: FAIL。

**Step 3: 最小实现**

按 N、O、P、Q 顺序实现；应用服务只使用端口，故障注入必须能在每个摄取检查点触发。

**Step 4: 验证**

Run: `uv run pytest tests/unit tests/contract tests/component tests/integration -m "not external" -v`  
Expected: PASS。

**Step 5: 提交**

每个 Phase 原子提交，并在 Q 完成后打内部里程碑标签候选 `m4-query-ready`。

### Task 6：完成 MCP、CLI 与 Dashboard（Phase R–T）

**Files:**
- Create: `src/modular_rag/interfaces/mcp/*.py`
- Create: `src/modular_rag/interfaces/cli/*.py`
- Create: `src/modular_rag/interfaces/dashboard/app.py`
- Create: `src/modular_rag/interfaces/dashboard/services.py`
- Create: `src/modular_rag/interfaces/dashboard/pages/*.py`
- Test: `tests/mcp/test_stdio_server.py`
- Test: `tests/integration/cli/`
- Test: `tests/dashboard/`

**Step 1: 写失败测试**

先通过子进程测试 MCP initialize/list tools/tool call，并分别捕获 stdout 和 stderr。

```python
def test_mcp_stdout_contains_only_protocol_frames(mcp_process):
    response, extra_stdout = mcp_process.call_tool("list_documents", {})
    assert response.is_success
    assert extra_stdout == b""
```

**Step 2: 确认失败**

Run: `uv run pytest tests/mcp tests/integration/cli tests/dashboard -v`  
Expected: FAIL。

**Step 3: 最小实现**

依次实现 MCP、CLI、Dashboard。三种入口均从 `bootstrap.build_container()` 获取应用服务，不直接构造适配器。

**Step 4: 验证**

Run: `uv run pytest tests/mcp tests/integration/cli tests/dashboard -v`  
Expected: PASS；写 tools 默认返回 disabled 错误。

**Step 5: 提交**

R、S、T 各自独立提交；MCP 提交前必须手工检查 stderr/stdout 分离。

### Task 7：完成评估、文档、容器与发布（Phase U–Z）

**Files:**
- Create: `src/modular_rag/application/evaluation/*.py`
- Create: `src/modular_rag/adapters/evaluators/*.py`
- Create: `tests/golden/`
- Create: `tests/quality/`
- Create: `docs/architecture/`
- Create: `docs/modules/`
- Create: `docs/interview/`
- Create: `Dockerfile`
- Create: `compose.yaml`
- Create: `scripts/verify_release.sh`
- Create: `CHANGELOG.md`

**Step 1: 写失败测试**

先验证指标手算结果、阈值失败和评估报告指纹；再增加容器与文档检查。

```python
def test_mrr_matches_expected_value():
    rankings = [["x", "relevant"], ["relevant"]]
    assert mrr(rankings, relevant_ids={"relevant"}) == pytest.approx(0.75)
```

**Step 2: 确认失败**

Run: `uv run pytest tests/quality -v`  
Expected: FAIL，指标或评估服务尚未实现。

**Step 3: 逐 Phase 最小实现**

完成自定义指标、可选 Ragas、评估服务，再补齐同构文档、非 root Dockerfile、Compose profiles 和发布脚本。

**Step 4: 完整发布验证**

Run:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -m "not external" --cov=modular_rag --cov-report=term-missing
docker compose build
./scripts/verify_release.sh
```

Expected: 全部 PASS；质量指标达到 `settings.yaml` 门禁；容器以非 root 运行且数据可持久化。

**Step 5: 提交与发布候选**

U–Z 分别提交。Z 阶段只在 Dev Spec 的 Definition of Done 全部满足后创建 v1.0 发布候选。

## 计划完成判定

- `docs/dev-spec.md` 的 A–Z 进度表全部为“已完成”。
- 非 external 测试、静态检查、质量门禁和容器验证全部通过。
- MCP stdio 冒烟测试证明 stdout 无污染。
- README、架构文档、模块文档、面试题和部署指南齐全。
- 服务器上的 Docker Compose 数据备份与恢复演练成功。
