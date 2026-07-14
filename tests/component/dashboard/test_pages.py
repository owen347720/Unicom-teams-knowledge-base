import pytest
from streamlit.testing.v1 import AppTest


def _overview() -> None:
    from modular_rag.interfaces.dashboard.pages import render_overview

    render_overview()


def _data_browser() -> None:
    from modular_rag.interfaces.dashboard.pages import render_data_browser

    render_data_browser()


def _ingestion() -> None:
    from modular_rag.interfaces.dashboard.pages import render_ingestion

    render_ingestion()


def _traces() -> None:
    from modular_rag.interfaces.dashboard.pages import render_traces

    render_traces()


def _evaluation() -> None:
    from modular_rag.interfaces.dashboard.pages import render_evaluation

    render_evaluation()


@pytest.mark.parametrize(
    ("page", "title", "required_text"),
    [
        (_overview, "系统纵览", "KNOWLEDGE OPERATIONS"),
        (_data_browser, "数据浏览", "检索已摄取的文档与标准化 Chunk"),
        (_ingestion, "Ingestion 管理", "摄取新文档"),
        (_traces, "追踪查看", "Query / Ingestion 全链路"),
        (_evaluation, "评估面板", "质量基线"),
    ],
)
def test_dashboard_pages_render_without_runtime_exceptions(
    page: object, title: str, required_text: str
) -> None:
    app = AppTest.from_function(page).run()  # type: ignore[arg-type]

    assert not app.exception
    assert app.title[0].value == title
    rendered = "\n".join(item.value for item in app.markdown)
    assert required_text in rendered


def test_rebuild_index_requires_explicit_confirmation() -> None:
    app = AppTest.from_function(_ingestion).run()

    assert app.checkbox[0].label == "我确认要重建全部派生索引"
    assert not app.checkbox[0].value
    assert app.button[1].disabled
