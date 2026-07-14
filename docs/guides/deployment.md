# Docker Compose 部署

该部署面向单机或小型服务器：没有 HTTP API、外部数据库和消息队列。Dashboard 是唯一
监听端口的进程；MCP 仍通过 stdio 交互。

## 准备服务器

安装 Docker Engine 与 Compose plugin，复制项目后执行：

```bash
cp settings.example.yaml settings.yaml
cp .env.example .env
chmod 600 .env
```

编辑 `.env` 填写真实模型配置。密钥只在容器启动时注入，不进入镜像层或 Compose 文件。
编辑 `settings.yaml` 时保持 `storage.data_dir: /app/data` 和
`observability.trace_path: /app/data/traces/events.jsonl`，确保数据落在持久化卷。

## Dashboard profile

默认只绑定服务器回环地址，适合通过 SSH 隧道访问：

```bash
docker compose --profile dashboard up -d --build
docker compose ps
docker compose logs --tail=100 dashboard
```

本机建立 SSH 隧道：

```bash
ssh -L 8501:127.0.0.1:8501 user@server
```

然后访问 `http://127.0.0.1:8501`。如必须直接暴露端口，把 `.env` 中
`DASHBOARD_BIND_ADDRESS` 改为 `0.0.0.0`，并在防火墙或反向代理层增加 TLS 和访问控制。
健康检查使用 Streamlit 内置 `/_stcore/health`，不会调用外部模型。

## stdio MCP profile

stdio 进程不能用 `compose up -d` 当作网络服务。客户端应执行：

```bash
docker compose run --rm -T mcp
```

`-T` 关闭伪终端，保留干净的 stdin/stdout 协议流。支持 SSH 的桌面客户端可以把 command
设为 `ssh`，args 指向服务器并执行上述命令，例如：

```json
{
  "command": "ssh",
  "args": ["user@server", "cd /srv/modular-rag && docker compose run --rm -T mcp"]
}
```

先用 `ssh user@server true` 验证免交互密钥登录，避免密码提示污染 MCP 帧。MCP profile
不映射端口，默认也不注册写工具。

## 持久化、备份与恢复

`rag-data` 保存 SQLite、Chroma、BM25 与 Trace。容器重启和重新构建镜像不会删除卷：

```bash
docker volume ls
docker compose --profile dashboard restart dashboard
```

不要执行 `docker compose down -v`，除非明确要销毁知识库。备份前停止 Dashboard，并确保
没有 MCP 摄取进程，然后把卷内容打包到宿主机受限目录。恢复时先恢复 SQLite，再启动临时
容器执行 `modular-rag rebuild-index` 重建派生索引，最后运行黄金集评估。

## 安全与资源限制

运行用户 UID 为 10001，根文件系统只读，所有 Linux capabilities 被移除，并启用
`no-new-privileges`。只有 `/app/data` 和 `/tmp` 可写。Compose 默认限制 2 CPU、2 GiB 内存
和 256 个进程；大型本地模型或海量索引需要按测量结果调整。

## 升级与回滚

1. 备份 `rag-data` 并记录当前镜像 ID。
2. 拉取新代码，执行 `docker compose build --pull`。
3. 用黄金集和临时数据卷验证新镜像。
4. 重启 Dashboard；stdio MCP 会在下次调用时自动使用新镜像。
5. 异常时切回上一个 Git tag/镜像，恢复同一时点备份。

数据库迁移必须保持向后兼容。Embedding 或分块配置变化不是普通滚动升级，应生成新版本并
完整重建索引。
