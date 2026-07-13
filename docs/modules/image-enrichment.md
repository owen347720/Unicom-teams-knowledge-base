# 图片描述增强

图片使用 Vision Provider 转换为结构化 `ImageDescription`，不生成多模态向量。缓存键由图片 bytes 与 Prompt 版本共同计算，Prompt 变化会自然触发重建。

缓存文件采用临时文件原子替换，异步锁保护单进程并发。Vision 调用使用 Semaphore 限制并发。单图失败返回错误码并继续批次，文本摄取不会因此中止。
