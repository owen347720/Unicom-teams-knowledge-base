"""Streamlit multipage router."""

import asyncio
from os import getenv
from pathlib import Path
from typing import TYPE_CHECKING

import streamlit as st

from modular_rag.interfaces.dashboard.data import DashboardData, EmptyDashboardData
from modular_rag.interfaces.dashboard.pages import (
    render_data_browser,
    render_evaluation,
    render_ingestion,
    render_overview,
    render_traces,
    set_dashboard_data,
)

if TYPE_CHECKING:
    from modular_rag.bootstrap import ApplicationContainer


def create_dashboard(data: DashboardData | None = None) -> None:
    st.set_page_config(
        page_title="Modular RAG · Operations",
        page_icon=":material/hub:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    set_dashboard_data(data or EmptyDashboardData())
    page = st.navigation(
        [
            st.Page(render_overview, title="系统纵览", icon=":material/monitoring:", default=True),
            st.Page(render_data_browser, title="数据浏览", icon=":material/database:"),
            st.Page(render_ingestion, title="Ingestion 管理", icon=":material/input:"),
            st.Page(render_traces, title="追踪查看", icon=":material/account_tree:"),
            st.Page(render_evaluation, title="评估面板", icon=":material/experiment:"),
        ]
    )
    page.run()


@st.cache_resource
def _configured_container(settings_path: str) -> "ApplicationContainer":
    from modular_rag.bootstrap import build_container
    from modular_rag.infrastructure.config.loader import load_settings

    return asyncio.run(build_container(load_settings(Path(settings_path))))


def run_configured_dashboard() -> None:
    """Render the dashboard with the same configured services as CLI and MCP."""

    settings_path = getenv("RAG_SETTINGS_PATH", "settings.yaml")
    create_dashboard(_configured_container(settings_path).dashboard)


if __name__ == "__main__":
    run_configured_dashboard()
