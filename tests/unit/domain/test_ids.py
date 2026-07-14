from modular_rag.domain.ids import new_id, stable_id


def test_new_id_has_prefix_and_is_unique() -> None:
    first = new_id("doc")
    second = new_id("doc")

    assert first.startswith("doc_")
    assert second.startswith("doc_")
    assert first != second


def test_stable_id_is_deterministic_and_namespaced() -> None:
    first = stable_id("chk", "document-1", "section-2", "0")
    second = stable_id("chk", "document-1", "section-2", "0")

    assert first == second
    assert first.startswith("chk_")
    assert first != stable_id("chk", "document-1", "section-2", "1")
