# Chroma 稠密索引

Chroma 使用本地 `PersistentClient`，项目显式提供 Embedding，不启用 Chroma 默认嵌入函数。Chunk ID 作为记录 ID，重复 upsert 会更新同一记录。

Collection 元数据保存 Embedding 配置指纹。启动时若指纹变化，适配器返回 `VECTORSTORE_FINGERPRINT_MISMATCH`，要求显式重建索引。查询距离转换成单调递减的内部相似度分数，但融合阶段只依赖排名。
