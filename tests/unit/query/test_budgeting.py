from modular_rag.application.query.budgeting import ContextBudgeter, estimate_tokens
from modular_rag.application.query.citations import CitationBuilder
from modular_rag.domain.chunks import Chunk, ScoredChunk


def _scored(
    chunk_id: str,
    text: str,
    *,
    document_id: str = "doc-1",
    title: str = "Guide",
    page: int | None = 1,
) -> ScoredChunk:
    return ScoredChunk(
        chunk=Chunk(
            id=chunk_id,
            document_version_id="version-1",
            text=text,
            retrieval_text=text,
            ordinal=0,
            metadata={"document_id": document_id, "title": title, "page": page},
        ),
        score=0.8,
    )


def test_budgeter_never_exceeds_budget_and_removes_duplicate_chunks() -> None:
    first = _scored("a", "alpha beta")
    second = _scored("b", "这是较长的中文证据")
    budgeter = ContextBudgeter(max_tokens=estimate_tokens(first.chunk.retrieval_text))

    fitted = budgeter.fit([first, first, second])

    assert [item.chunk.id for item in fitted.chunks] == ["a"]
    assert fitted.used_tokens <= fitted.max_tokens


def test_unicode_estimator_does_not_treat_all_chinese_as_one_token() -> None:
    assert estimate_tokens("知识库问答") >= 5
    assert estimate_tokens("abcdefgh") == 2


def test_citation_builder_maps_labels_to_evidence_and_validates_answer() -> None:
    chunks = [
        _scored("a", "first", document_id="doc-a", title="Alpha", page=2),
        _scored("b", "second", document_id="doc-b", title="Beta", page=None),
    ]

    bundle = CitationBuilder().build_prompt_context(chunks)

    assert "[S1] first" in bundle.context
    assert "[S2] second" in bundle.context
    assert bundle.evidence[0].document_id == "doc-a"
    assert bundle.evidence[0].page == 2
    assert CitationBuilder().validate_citations("Answer [S2] and [S1].", bundle)
    assert not CitationBuilder().validate_citations("Bad [S3].", bundle)


def test_empty_context_never_accepts_invented_citation() -> None:
    bundle = CitationBuilder().build_prompt_context([])

    assert bundle.context == ""
    assert bundle.evidence == ()
    assert CitationBuilder().validate_citations("No evidence available.", bundle)
    assert not CitationBuilder().validate_citations("Invented [S1].", bundle)
