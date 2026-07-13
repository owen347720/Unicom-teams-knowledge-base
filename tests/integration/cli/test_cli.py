import json
from datetime import UTC, datetime
from pathlib import Path

from typer.testing import CliRunner

from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.queries import QueryRequest, QueryResult
from modular_rag.interfaces.cli.app import CliServices, create_cli


class StubQueryService:
    fail = False

    async def query(self, request: QueryRequest) -> QueryResult:
        if self.fail:
            raise DomainError(code="QUERY_FAILED", safe_message="safe failure")
        return QueryResult(f"answer {request.question}", (), "tr_cli")

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        del question, top_k
        return SearchResult((), False)


class StubIngestionService:
    async def ingest(self, command: IngestCommand) -> IngestionResult:
        now = datetime.now(UTC)
        document = Document("doc-1", command.title or "Guide", command.source.as_uri(), now)
        version = DocumentVersion(
            "ver-1", "doc-1", "0" * 64, "v1", IngestionStatus.COMPLETED, now
        )
        return IngestionResult(document, version, ())

    async def delete(self, document_id: str) -> None:
        del document_id

    async def rebuild_indexes(self) -> None:
        return None


class StubDocuments:
    async def list_documents(self, *, limit: int, offset: int) -> list[Document]:
        del limit, offset
        return [Document("doc-1", "Guide", "file:///guide.pdf", datetime.now(UTC))]


class StubEvaluator:
    async def evaluate_path(self, dataset: Path) -> dict[str, object]:
        return {"dataset": dataset.name, "hit_rate": 1.0}


def _services(query: StubQueryService | None = None) -> CliServices:
    return CliServices(
        query=query or StubQueryService(),
        ingestion=StubIngestionService(),
        documents=StubDocuments(),
        evaluator=StubEvaluator(),
        config_checker=lambda path: {"valid": True, "path": path.name},
    )


def test_cli_help_lists_all_operational_commands() -> None:
    result = CliRunner().invoke(create_cli(_services()), ["--help"])

    assert result.exit_code == 0
    for command in (
        "query",
        "ingest",
        "documents",
        "rebuild-index",
        "evaluate",
        "config-check",
    ):
        assert command in result.stdout


def test_cli_query_and_operational_commands_support_json(tmp_path: Path) -> None:
    runner = CliRunner()
    app = create_cli(_services())
    source = tmp_path / "guide.pdf"
    source.write_bytes(b"pdf")
    dataset = tmp_path / "eval.jsonl"
    dataset.write_text("{}\n", encoding="utf-8")

    query = runner.invoke(app, ["query", "hello", "--json"])
    ingest = runner.invoke(app, ["ingest", str(source), "--json"])
    documents = runner.invoke(app, ["documents", "--json"])
    rebuild = runner.invoke(app, ["rebuild-index", "--json"])
    evaluate = runner.invoke(app, ["evaluate", str(dataset), "--json"])
    config = runner.invoke(app, ["config-check", "--path", str(source), "--json"])

    assert json.loads(query.stdout)["trace_id"] == "tr_cli"
    assert json.loads(ingest.stdout)["document_id"] == "doc-1"
    assert json.loads(documents.stdout)[0]["title"] == "Guide"
    assert json.loads(rebuild.stdout) == {"ok": True}
    assert json.loads(evaluate.stdout)["hit_rate"] == 1.0
    assert json.loads(config.stdout)["valid"] is True


def test_cli_maps_domain_failure_to_stable_json_and_nonzero_exit() -> None:
    query = StubQueryService()
    query.fail = True

    result = CliRunner().invoke(create_cli(_services(query)), ["query", "hello", "--json"])

    assert result.exit_code == 1
    assert json.loads(result.stderr) == {
        "error": {"code": "QUERY_FAILED", "message": "safe failure"}
    }
