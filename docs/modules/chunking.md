# 结构感知智能分块

`MarkdownChunker` 先按 Markdown 标题构建章节路径，再仅在章节内部调用 `RecursiveCharacterTextSplitter`。因此超长内容可以递归拆分，而独立章节不会被简单定长窗口拼在一起。

每个 Chunk 保存原始 `text` 和带 `文档 > 章节` 前缀的 `retrieval_text`。稳定 ID 由解析文档 ID、章节路径和章节内序号生成。`SemanticRefiner` 将过短尾块在不超过上限时并回前块。

当前“语义”以文档结构和确定性边界修正为主；基于 Embedding 的主题漂移检测应作为后续可选 Refiner，而不是首版强依赖。
