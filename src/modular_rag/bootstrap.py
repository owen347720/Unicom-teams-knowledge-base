"""Configuration-driven composition root shared by MCP, CLI, and Dashboard."""

from dataclasses import dataclass
from hashlib import sha256

from modular_rag.adapters.chunkers.markdown_chunker import MarkdownChunker
from modular_rag.adapters.evaluators.custom_evaluator import CustomEvaluator
from modular_rag.adapters.models.openai_compatible_embedding import OpenAICompatibleEmbedding
from modular_rag.adapters.models.openai_compatible_llm import OpenAICompatibleLLM
from modular_rag.adapters.parsers.markitdown_parser import MarkItDownParser
from modular_rag.adapters.persistence.database import Database
from modular_rag.adapters.persistence.document_repository import SqliteDocumentRepository
from modular_rag.adapters.persistence.evaluation_repository import SqliteEvaluationRepository
from modular_rag.adapters.persistence.ingestion_repository import SqliteIngestionRepository
from modular_rag.adapters.sparse_retrievers.bm25_retriever import BM25Retriever
from modular_rag.adapters.vectorstores.chroma_store import ChromaVectorStore
from modular_rag.application.evaluation.service import EvaluationService
from modular_rag.application.ingestion.pipeline import IngestionPipeline
from modular_rag.application.ingestion.service import IngestionService
from modular_rag.application.observability.service import TraceService
from modular_rag.application.query.budgeting import ContextBudgeter
from modular_rag.application.query.fusion import RRFFusion
from modular_rag.application.query.pipeline import QueryPipeline
from modular_rag.application.query.service import QueryService
from modular_rag.infrastructure.config.loader import load_settings, settings_fingerprint
from modular_rag.infrastructure.config.schema import AppSettings
from modular_rag.infrastructure.logging.jsonl_trace import JsonlTraceWriter
from modular_rag.interfaces.cli.app import CliServices
from modular_rag.interfaces.dashboard.services import DashboardService


@dataclass(slots=True)
class ApplicationContainer:
    settings: AppSettings
    database: Database
    query: QueryService
    ingestion: IngestionService
    evaluation: EvaluationService
    dashboard: DashboardService
    cli: CliServices
    llm: OpenAICompatibleLLM
    embedding: OpenAICompatibleEmbedding

    async def close(self) -> None:
        await self.llm.aclose()
        await self.embedding.aclose()
        await self.database.dispose()


async def build_container(settings: AppSettings) -> ApplicationContainer:
    data_dir = settings.storage.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    database = Database(data_dir / "rag.sqlite3")
    await database.create_schema()
    documents = SqliteDocumentRepository(database.session_factory)
    states = SqliteIngestionRepository(database.session_factory)
    evaluation_repository = SqliteEvaluationRepository(database.session_factory)

    llm_settings = settings.models.llm
    embedding_settings = settings.models.embedding or llm_settings
    llm = OpenAICompatibleLLM(
        base_url=llm_settings.base_url,
        api_key=llm_settings.api_key.get_secret_value(),
        model=llm_settings.model,
        timeout_seconds=llm_settings.timeout_seconds,
        max_retries=llm_settings.max_retries,
    )
    embedding = OpenAICompatibleEmbedding(
        base_url=embedding_settings.base_url,
        api_key=embedding_settings.api_key.get_secret_value(),
        model=embedding_settings.model,
        timeout_seconds=embedding_settings.timeout_seconds,
        max_retries=embedding_settings.max_retries,
    )
    embedding_fingerprint = sha256(
        f"{embedding_settings.base_url}\0{embedding_settings.model}".encode()
    ).hexdigest()
    vector_store = ChromaVectorStore(
        path=data_dir / "chroma",
        collection_name="knowledge_chunks",
        embedding_fingerprint=embedding_fingerprint,
    )
    sparse = BM25Retriever(data_dir / "bm25" / "index.json")
    trace = TraceService(JsonlTraceWriter(settings.observability.trace_path))
    chunking = settings.chunking
    ingestion = IngestionService(
        IngestionPipeline(
            documents=documents,
            states=states,
            parser=MarkItDownParser(),
            chunker=MarkdownChunker(
                chunk_size=chunking.chunk_size,
                chunk_overlap=chunking.chunk_overlap,
                min_chunk_size=chunking.min_chunk_size,
            ),
            embedding=embedding,
            vector_store=vector_store,
            sparse_index=sparse,
            pipeline_version="v1",
        )
    )
    retrieval = settings.retrieval
    query = QueryService(
        QueryPipeline(
            embedding=embedding,
            sparse=sparse,
            vector_store=vector_store,
            fusion=RRFFusion(rrf_k=retrieval.rrf_k),
            budgeter=ContextBudgeter(max_tokens=retrieval.context_max_tokens),
            llm=llm,
            trace=trace,
            generation_timeout_seconds=llm_settings.timeout_seconds,
        )
    )
    evaluator = CustomEvaluator(
        search=query,
        top_k=retrieval.top_k,
        settings_fingerprint=settings_fingerprint(settings),
    )
    evaluation = EvaluationService(
        evaluator=evaluator,
        repository=evaluation_repository,
        thresholds=settings.evaluation.thresholds,
    )
    dashboard = DashboardService(
        documents=documents,
        states=states,
        ingestion=ingestion,
        evaluations=evaluation,
        trace_path=settings.observability.trace_path,
    )
    cli = CliServices(
        query=query,
        ingestion=ingestion,
        documents=documents,
        evaluator=evaluation,
        config_checker=lambda path: {
            "valid": True,
            "fingerprint": settings_fingerprint(load_settings(path)),
        },
    )
    return ApplicationContainer(
        settings=settings,
        database=database,
        query=query,
        ingestion=ingestion,
        evaluation=evaluation,
        dashboard=dashboard,
        cli=cli,
        llm=llm,
        embedding=embedding,
    )
