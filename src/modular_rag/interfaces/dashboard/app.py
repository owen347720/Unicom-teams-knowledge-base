"""Streamlit multipage router."""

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


if __name__ == "__main__":
    create_dashboard()
