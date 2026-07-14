# 运行维护指南

## 日常检查

Dashboard 提供系统纵览、数据浏览、Ingestion 管理、Trace 查看和评估面板。命令行可执行：

```bash
uv run modular-rag documents
uv run modular-rag evaluate tests/golden/retrieval.jsonl --json
```

重点观察失败摄取任务、`degraded` 查询比例、模型耗时、无证据回答比例和质量门禁变化。
Trace 是 JSONL，可逐行处理；字段已递归脱敏，但仍应限制数据目录权限。

## 故障恢复

SQLite 是事实来源，Chroma 与 BM25 是派生数据。索引损坏、Embedding 模型变更或版本不匹配
时，先停止写入，再执行：

```bash
uv run modular-rag rebuild-index
```

该操作会读取 active 且 completed 的 Chunk 重建索引。Dashboard 中对应操作要求二次确认。
不要只恢复 Chroma 而不恢复同一时点的 SQLite。

## 备份

使用 SQLite 在线备份 API 创建带 SHA-256 清单的一致快照：

```bash
uv run python scripts/backup.py create ./data ./backups
uv run python scripts/backup.py restore ./backups/backup-时间戳 ./restored-data
```

对应应用 API 是 `create_backup()` 与 `restore_backup()`。恢复目标必须为空，完整性校验失败
会拒绝恢复。Chroma/BM25 不进入权威备份，之后从 SQLite 重建。恢复演练步骤：

1. 停止所有进程并复制当前数据目录。
2. 将备份恢复到一个新的空目录。
3. 把 `storage.data_dir` 指向新目录并运行 `documents`。
4. 执行 `rebuild-index`，再用固定黄金集评估。
5. 对比文档数、active 版本数和质量门禁后再切换流量。

## 性能基线

发布前运行不依赖模型和网络的 RRF 热路径基准：

```bash
uv run python scripts/benchmark.py --iterations 1000 --candidates 100
```

输出是 JSON，记录耗时和每秒操作数。该结果用于发现同一机器上的显著回退，不应跨 CPU
直接比较；真实端到端延迟还需结合 Trace 中的解析、Embedding、检索和生成阶段统计。

## 常见问题

- 模型连接失败：检查 OpenAI-compatible `base_url` 是否包含正确 API 前缀，并查看 stderr。
- 向量维度变化：停止摄取，确认新模型配置，重建全部派生索引。
- 单路检索降级：根据 `trace_id` 查看 Chroma/BM25 子阶段异常，不必立即中断只读查询。
- stdio 客户端无响应：确认没有普通日志写 stdout，并用绝对配置路径启动 MCP。
- 摄取重复或中断：使用同一来源重试；内容哈希和阶段检查点会保证幂等恢复。

## 升级原则

升级前备份数据并运行黄金集；升级后先执行配置检查与数据库迁移，再运行质量回归。涉及
Embedding、分块策略或流水线版本的变更应生成新版本并重建索引，不能静默复用旧结果。
