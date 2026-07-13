"""CLI commands backed by the same application services as MCP."""

import asyncio
import json
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from importlib import import_module
from os import environ
from pathlib import Path
from typing import Annotated, Any, NoReturn, Protocol, cast

import typer

from modular_rag.application.ingestion.commands import IngestCommand
from modular_rag.domain.documents import Document
from modular_rag.domain.errors import DomainError
from modular_rag.domain.queries import QueryRequest
from modular_rag.interfaces.mcp.tools import IngestionUseCases, QueryUseCases

JsonOption = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]


class DocumentReader(Protocol):
    async def list_documents(self, *, limit: int, offset: int) -> list[Document]: ...


class EvaluationRunner(Protocol):
    async def evaluate_path(self, dataset: Path) -> Mapping[str, object]: ...


ConfigChecker = Callable[[Path], Mapping[str, object]]


@dataclass(frozen=True, slots=True)
class CliServices:
    query: QueryUseCases
    ingestion: IngestionUseCases
    documents: DocumentReader
    evaluator: EvaluationRunner
    config_checker: ConfigChecker


def create_cli(services: CliServices) -> typer.Typer:
    app = typer.Typer(
        name="modular-rag",
        help="Operate the local modular RAG knowledge base.",
        no_args_is_help=True,
        pretty_exceptions_show_locals=False,
    )

    @app.command()
    def query(
        question: Annotated[str, typer.Argument(help="Question to answer.")],
        top_k: Annotated[int, typer.Option("--top-k", min=1)] = 8,
        json_output: JsonOption = False,
    ) -> None:
        """Query the knowledge base and generate a grounded answer."""

        result = _execute(
            services.query.query(QueryRequest(question=question, top_k=top_k)), json_output
        )
        payload = {
            "answer": result.answer,
            "evidence": [
                {
                    "chunk_id": item.chunk_id,
                    "document_id": item.document_id,
                    "title": item.title,
                    "page": item.page,
                    "score": item.score,
                }
                for item in result.evidence
            ],
            "trace_id": result.trace_id,
            "degraded": result.degraded,
        }
        _emit(payload, json_output, human=result.answer)

    @app.command()
    def ingest(
        source: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
        title: Annotated[str | None, typer.Option("--title")] = None,
        json_output: JsonOption = False,
    ) -> None:
        """Ingest or update a local document."""

        result = _execute(
            services.ingestion.ingest(IngestCommand(source=source, title=title)), json_output
        )
        payload = {
            "document_id": result.document.id,
            "version_id": result.version.id,
            "status": result.version.status.value,
            "chunk_count": len(result.chunks),
            "idempotent": result.idempotent,
        }
        _emit(payload, json_output, human=f"ingested {result.document.id}")

    @app.command()
    def documents(
        limit: Annotated[int, typer.Option("--limit", min=1, max=1000)] = 100,
        offset: Annotated[int, typer.Option("--offset", min=0)] = 0,
        json_output: JsonOption = False,
    ) -> None:
        """List known documents."""

        result = _execute(
            services.documents.list_documents(limit=limit, offset=offset), json_output
        )
        payload = [
            {
                "id": item.id,
                "title": item.title,
                "source_uri": item.source_uri,
                "created_at": item.created_at.isoformat(),
            }
            for item in result
        ]
        _emit(payload, json_output, human="\n".join(f"{item.id}\t{item.title}" for item in result))

    @app.command("rebuild-index")
    def rebuild_index(json_output: JsonOption = False) -> None:
        """Rebuild all derived indexes from active SQLite chunks."""

        _execute(services.ingestion.rebuild_indexes(), json_output)
        _emit({"ok": True}, json_output, human="indexes rebuilt")

    @app.command()
    def evaluate(
        dataset: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
        json_output: JsonOption = False,
    ) -> None:
        """Run the configured evaluation framework against a dataset."""

        result = _execute(services.evaluator.evaluate_path(dataset), json_output)
        payload = dict(result)
        _emit(payload, json_output, human=json.dumps(payload, ensure_ascii=False, indent=2))

    @app.command("config-check")
    def config_check(
        path: Annotated[Path, typer.Option("--path", exists=True, dir_okay=False)] = Path(
            "settings.yaml"
        ),
        json_output: JsonOption = False,
    ) -> None:
        """Validate configuration without starting models or services."""

        try:
            payload = dict(services.config_checker(path))
        except (DomainError, ValueError) as error:
            _abort(error, json_output)
        _emit(payload, json_output, human="configuration valid")

    return app


def _execute[T](awaitable: Coroutine[Any, Any, T], json_output: bool) -> T:
    try:
        return asyncio.run(awaitable)
    except DomainError as error:
        _abort(error, json_output)


def _abort(error: Exception, json_output: bool) -> NoReturn:
    if isinstance(error, DomainError):
        code = error.code
        message = error.safe_message
    else:
        code = "INVALID_CONFIGURATION"
        message = str(error)
    payload = {"error": {"code": code, "message": message}}
    typer.echo(
        json.dumps(payload, ensure_ascii=False) if json_output else f"{code}: {message}",
        err=True,
    )
    raise typer.Exit(code=1)


def _emit(payload: object, json_output: bool, *, human: str) -> None:
    typer.echo(json.dumps(payload, ensure_ascii=False) if json_output else human)


def _load_external_services() -> CliServices:
    factory_path = environ.get("MODULAR_RAG_SERVICE_FACTORY")
    if not factory_path or ":" not in factory_path:
        raise RuntimeError(
            "set MODULAR_RAG_SERVICE_FACTORY=module:function until the runtime "
            "bootstrap is configured"
        )
    module_name, function_name = factory_path.split(":", maxsplit=1)
    factory = getattr(import_module(module_name), function_name)
    return cast(CliServices, factory())


def main() -> None:
    create_cli(_load_external_services())()
