"""Five operational pages required by the development specification."""

from collections.abc import Mapping, Sequence
from typing import cast

import streamlit as st

from modular_rag.interfaces.dashboard.data import DashboardData, EmptyDashboardData
from modular_rag.interfaces.dashboard.style import page_intro

_DATA_KEY = "_modular_rag_dashboard_data"


def set_dashboard_data(data: DashboardData) -> None:
    st.session_state[_DATA_KEY] = data


def _data() -> DashboardData:
    return cast(DashboardData, st.session_state.get(_DATA_KEY, EmptyDashboardData()))


def _table(rows: Sequence[Mapping[str, object]], *, empty_message: str) -> None:
    if rows:
        st.dataframe(list(rows), use_container_width=True, hide_index=True)
    else:
        st.info(empty_message)


def render_overview() -> None:
    page_intro(
        "KNOWLEDGE OPERATIONS / LIVE",
        "系统纵览",
        "一屏判断知识库是否健康: 数据规模 / 摄取状态 / 查询延迟 / 近期负载。",
    )
    snapshot = _data().overview()
    columns = st.columns(4)
    columns[0].metric("文档", snapshot.document_count)
    columns[1].metric("Chunks", snapshot.chunk_count)
    columns[2].metric("运行中任务", snapshot.active_jobs)
    columns[3].metric("失败任务", snapshot.failed_jobs)
    st.subheader("查询脉搏")
    if snapshot.daily_queries:
        st.line_chart(list(snapshot.daily_queries), height=220)
    else:
        st.info("尚无查询时间序列。完成首次 MCP 或 CLI 查询后将在此显示。")
    st.caption(f"P95 latency · {snapshot.p95_latency_ms:.1f} ms")


def render_data_browser() -> None:
    page_intro(
        "SOURCE OF TRUTH / SQLITE",
        "数据浏览",
        "检索已摄取的文档与标准化 Chunk, 核对进入双路索引前的事实数据。",
    )
    query = st.text_input("搜索 Chunk", placeholder="标题、关键词或 Chunk ID")
    documents, chunks = st.tabs(["文档", "Chunks"])
    with documents:
        _table(_data().documents(), empty_message="当前没有文档。请先进入 Ingestion 管理。")
    with chunks:
        _table(_data().chunks(query), empty_message="没有匹配的 Chunk。")


def render_ingestion() -> None:
    page_intro(
        "PIPELINE CONTROL / LOCAL",
        "Ingestion 管理",
        "摄取新文档, 观察解析 / 增强 / 分块 / 双索引检查点, 并可从 SQLite 重建索引。",
    )
    left, right = st.columns([2, 1])
    with left:
        path = st.text_input("本地文件路径", placeholder="/data/manual.pdf")
        title = st.text_input("显示标题 (可选)")
        if st.button("摄取新文档", type="primary", disabled=not bool(path)):
            try:
                result = _data().ingest(path, title or None)
                st.success("摄取任务完成")
                st.json(dict(result))
            except RuntimeError as error:
                st.error(str(error))
    with right:
        st.markdown("### 派生索引")
        st.caption("从 active Chunk 全量重建 Chroma 与 BM25。")
        confirmed = st.checkbox("我确认要重建全部派生索引")
        if st.button("重建索引", disabled=not confirmed):
            try:
                _data().rebuild_indexes()
                st.success("索引已重建")
            except RuntimeError as error:
                st.error(str(error))
    st.subheader("任务队列")
    _table(_data().ingestion_jobs(), empty_message="当前没有摄取任务。")


def render_traces() -> None:
    page_intro(
        "TRACE LEDGER / JSONL",
        "追踪查看",
        "Query / Ingestion 全链路按 trace_id 回放, 定位降级 / 失败阶段 / 延迟热点。",
    )
    left, right = st.columns(2)
    trace_id = left.text_input("Trace ID", placeholder="tr_...")
    stage = right.selectbox(
        "阶段",
        ["全部", "retrieval", "rerank", "generation", "parsing", "indexing"],
    )
    _table(
        _data().traces(trace_id, "" if stage == "全部" else stage),
        empty_message="没有匹配的 Trace。",
    )


def render_evaluation() -> None:
    page_intro(
        "QUALITY GATE / REPEATABLE",
        "评估面板",
        "以固定数据集维护质量基线, 对比 Hit Rate / MRR / Ragas 指标与配置指纹。",
    )
    dataset_path = st.text_input("评估数据集", placeholder="data/eval/baseline.jsonl")
    if st.button("运行评估", type="primary", disabled=not bool(dataset_path)):
        try:
            st.json(dict(_data().run_evaluation(dataset_path)))
        except RuntimeError as error:
            st.error(str(error))
    st.subheader("质量基线")
    _table(_data().evaluation_runs(), empty_message="尚无评估运行记录。")
