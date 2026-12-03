# 本地启动速查

只看页面时，直接执行下面的「终端 3」。要自测聊天和业务查询，打开 Docker Desktop，再按顺序执行下列命令。

## 启动

**终端 0 · 模拟业务接口**

```bash
cd "$HOME/Documents/AI Agent（ERP助手）" && ./scripts/start.sh mock-erp
```

**终端 1 · MongoDB 和 MCP**

```bash
cd "$HOME/Documents/AI Agent（ERP助手）" && docker compose up -d mongo && FASTMCP_CHECK_FOR_UPDATES=off ./scripts/start.sh mcp
```

**终端 2 · FastAPI 后端**

```bash
cd "$HOME/Documents/AI Agent（ERP助手）" && ./scripts/start.sh api
```

**终端 3 · 前端工作台**

```bash
cd "$HOME/Documents/AI Agent（ERP助手）" && WATCHPACK_POLLING=true ./scripts/start.sh web
```

保持各终端打开。已经在运行的服务可跳过对应命令。

## 自测

1. 打开 [工作台](http://127.0.0.1:3000/)，确认页面能加载。
2. 打开 [后端健康检查](http://127.0.0.1:8000/health)，看到 JSON 表示 API 能响应。
3. 在工作台发送「查单品 PART-301 在上海仓的库存」，并对照终端 0 的 HTTP 请求日志。`warehouse_list` 可查到上海仓编码 `SH`，`inventory_page` 可按单品和仓库编码返回样例库存 12 件。

在项目根目录执行以下命令，从正在运行的 MCP 服务读取工具名称并对照当前 22 个工具的允许名单。

```bash
.venv/bin/python - <<'PY'
import asyncio

from fastmcp import Client
from src.agent.tool_policy import ERP_READ_TOOLS, MOCK_WRITE_TOOLS


async def main():
    async with Client("http://127.0.0.1:9000/sse") as client:
        names = {tool.name for tool in await client.list_tools()}
    expected = ERP_READ_TOOLS | MOCK_WRITE_TOOLS
    assert len(names) == 22 and names == expected, {
        "缺少": sorted(expected - names),
        "额外": sorted(names - expected),
    }
    print(f"MCP 工具清单匹配，共 {len(names)} 个")


asyncio.run(main())
PY
```

| 遇到的问题 | 先检查 |
| --- | --- |
| 页面能打开，发消息显示 `Failed to fetch` | 打开后端健康检查。打不开就查看终端 2，确认 FastAPI 在 `8000` 启动。 |
| 聊天能回复，但查不到业务工具 | 核对正在运行的 MCP 工具清单。若是旧进程，按终端 1 命令启动当前版本，再重启 FastAPI，让 Agent 重新发现工具。 |
| 终端提示 `No such file or directory` | 复制上面的完整命令，目录名是 `AI Agent（ERP助手）`。 |

## 停止

在各服务终端按 `Ctrl+C`。需要停止本项目的 MongoDB 时，在项目目录运行 `docker compose stop mongo`，数据卷会保留。

首次安装依赖或配置 `.env` 时，见 [项目启动文件](项目启动文件.md)。

## 本地模拟接口

从项目根目录启动。模拟服务使用仓库内的固定数据，可独立于聊天服务运行。

```bash
./scripts/start.sh mock-erp
```

可用 Apifox 导入 OpenAPI 文件，把本地环境的前置 URL 设为 `http://127.0.0.1:9100`。22 个 HTTP 业务接口覆盖供应商、单品、仓库、库存和采购订单。 [工具与接口说明](MCP-22-API.md) [mock-erp.openapi.json](mock-erp.openapi.json)

在库存接口传入 `partCode=PART-301`、`warehouseCode=SH`，查看 `data.records[0].currentQuantity`，应返回 `12`。改用 `warehouseCode=GZ`，应返回空列表。采购订单接口按单据日期筛选，起止日期均包含在查询范围内。

接口变更后，从正在运行的服务重新导出接口定义，再导入 Apifox。

```bash
curl --fail --silent --show-error http://127.0.0.1:9100/openapi.json -o docs/mock-erp.openapi.json
```
