# 数据流

## 摄取链路

```mermaid
sequenceDiagram
    participant U as CLI/MCP
    participant I as IngestionService
    participant DB as SQLite
    participant P as Parser/Enricher/Chunker
    participant E as Embedding
    participant V as Chroma
    participant B as BM25
    U->>I: ingest(source)
    I->>DB: 计算内容哈希并查询版本
    alt 已完成的相同版本
        DB-->>I: completed version
    else 新版本或失败重试
        I->>P: PDF → Markdown → 图片描述 → Chunk
        P-->>I: 标准化 Chunk
        I->>DB: 保存 Chunk 与阶段检查点
        I->>E: 批量生成稠密向量
        E-->>I: vectors
        I->>V: 幂等 upsert
        I->>B: 重建/写入稀疏索引
        I->>DB: 原子切换 active version
    end
    I-->>U: document/version/chunk_count
```

文档 ID 由规范化来源生成，版本 ID 包含内容哈希与流水线版本。系统先持久化标准化 Chunk，
再写派生索引；故障后可根据检查点重试。新版本只有在双索引成功后才激活，避免查询读到
半成品。重复输入不会重复调用模型。

## 查询链路

```mermaid
sequenceDiagram
    participant U as MCP/CLI
    participant Q as QueryPipeline
    participant E as Embedding
    participant V as Chroma
    participant B as BM25
    participant R as RRF/Reranker
    participant L as LLM
    participant T as Trace
    U->>Q: QueryRequest
    par 稠密召回
        Q->>E: embed(question)
        E->>V: search(vector)
    and 稀疏召回
        Q->>B: search(question)
    end
    Q->>R: 融合、精排、去重与预算裁剪
    alt 没有证据
        Q-->>U: 明确的空结果
    else 存在证据
        Q->>L: question + 编号上下文
        L-->>Q: answer + citation ids
        Q->>Q: 校验引用
        Q->>T: JSONL trace
        Q-->>U: answer/evidence/trace_id/degraded
    end
```

两路召回使用独立排名，由 RRF 融合。可选 Reranker 只处理粗排候选。上下文预算器在调用
LLM 前完成去重和裁剪；返回结果中的引用只能指向实际传入模型的证据。任一检索通道失败
时结果标记 `degraded=true`，便于 Dashboard 和 Trace 定位质量退化。

## 评估与观测

黄金数据集驱动查询服务，CustomEvaluator 计算 Hit Rate、Recall、MRR、nDCG；可选 Ragas
评估生成质量。每次报告记录数据集及配置指纹并写入 SQLite。摄取和查询事件写 JSONL，
Dashboard 只通过应用服务/仓储读取数据，不直接操纵具体适配器。
