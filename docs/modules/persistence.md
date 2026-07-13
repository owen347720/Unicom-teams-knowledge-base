# SQLite 持久化

SQLite 保存文档目录、版本、摄取任务、补偿任务和评估运行。连接默认启用 WAL、外键检查和 5 秒 busy timeout。

## 一致性边界

SQLite 事务只覆盖业务元数据。Chroma 与 BM25 不参加同一事务；应用层通过任务状态、active 版本切换和补偿任务实现最终一致性。

摄取任务使用 `revision` 做乐观并发控制。更新语句同时匹配任务 ID 和期望 revision，未命中时返回 `CONCURRENT_UPDATE`，避免后写覆盖先写。
