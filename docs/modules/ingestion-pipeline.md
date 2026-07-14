# 摄取应用服务

`IngestionPipeline` 按“内容哈希 → 解析 → 图片增强 → 分块 → 双索引 → 激活版本”执行。文档 ID 由规范化源 URI 稳定生成，版本 ID 同时包含内容哈希和流水线版本；同一输入重复提交会直接返回已完成版本，不重复调用模型或写索引。

SQLite 保存文档、版本状态与标准化 Chunk，是恢复和重建的事实来源。版本在每个阶段写入 `parsing/enriching/chunking/indexing` 检查点，异常持久化为 `failed`；重试复用相同版本并重新执行幂等步骤。新版本完成双索引后，SQLite 在单事务中切换 active 标记。

向量库和 BM25 都是派生索引。`rebuild_indexes()` 只读取 active 且 completed 的 Chunk；墓碑删除先取消 active，再清理向量版本并重建稀疏索引。图片描述以文本段落注入 Markdown，不使用 CLIP 图片向量。
