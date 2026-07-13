# 文档解析

`MarkItDownParser` 使用 MarkItDown 的 `convert()` API 将 PDF 转为 Markdown，并使用 PyMuPDF 单独提取嵌入图片。两项阻塞工作在线程中并行执行，输出统一映射为 `ParsedDocument`。

## 安全边界

- 只向 Parser 传入已授权的本地文件路径。
- MCP 不直接把任意 URI 交给 MarkItDown，避免非预期网络和文件访问。
- 适配器不启用 MarkItDown 插件。
- 第三方异常转换为 `DOCUMENT_PARSE_FAILED`，原始堆栈只进入内部 Trace。

Markdown 会统一换行符和行尾空格，首个一级标题作为文档标题。图片保留页码、媒体类型和稳定 ID。
