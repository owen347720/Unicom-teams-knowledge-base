# Streamlit 本地 Dashboard

Dashboard 使用官方推荐的 `st.Page` 与 `st.navigation` 组织五个页面：系统纵览、数据浏览、Ingestion 管理、追踪查看、评估面板。页面通过 `DashboardData` 视图端口读取数据，避免 UI 直接依赖 SQLAlchemy、Chroma 或应用服务实现。参考：[Streamlit 多页面官方文档](https://docs.streamlit.io/develop/concepts/multipage-apps/page-and-navigation)、[AppTest 官方文档](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)。

视觉采用“工业知识台账”方向：暖纸色网格背景、墨黑导航、氧化橙状态强调、无圆角边框和等宽信息字体。它强调本地运维工具的可读密度与可追溯感，避免通用 SaaS 卡片和紫色渐变风格。

每页支持安全空状态；在组合根尚未接入实际服务时可独立启动和测试。摄取、重建、评估动作只通过视图端口调用，重建全部索引需要二次确认。五页均由 `streamlit.testing.v1.AppTest` 执行渲染回归测试。
