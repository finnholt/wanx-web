# wanx-web

基于 `wan2.7-videoedit` 的网页版视频换人工具，支持多任务并发。

- 前端：原生 HTML + JS，上传视频和参考图、实时显示任务进度（SSE）
- 后端：FastAPI + asyncio
- 任务：DashScope `async_call` 异步提交，单协程统一轮询所有未完成任务
- 存储：SQLite（aiosqlite）；源视频/图片上传到阿里云 OSS 让 DashScope 拉取；结果视频下载到本地 `outputs/`

## 准备

### 1. 安装 uv

```bash
brew install uv          # macOS
# 或：curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. 安装依赖

```bash
cd /Users/tengxinde/Documents/Projects/Python/wanx-web
uv sync
```

### 3. 配置 `.env`

```bash
cp .env.example .env
```

要填的关键变量：
- `DASHSCOPE_API_KEY` — 阿里云百炼控制台拿
- `OSS_BUCKET` / `OSS_ENDPOINT` — 公共读 bucket，endpoint 形如 `oss-cn-hangzhou.aliyuncs.com`
- `OSS_ACCESS_KEY_ID` / `OSS_ACCESS_KEY_SECRET` — 建议用 RAM 子账号，仅授予该 bucket 的 `PutObject` / `DeleteObject` 权限
- `OSS_PREFIX` — bucket 内的 key 前缀，默认 `wanx/`

源视频/图片会先上传到 OSS，再把公网 URL 传给 DashScope；任务结束（成功或失败）后会自动从 OSS 删除。结果视频自动下载到本地 `outputs/`。

## 启动

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
# 或
uv run python -m app.main
```

浏览器打开 http://localhost:8000

## 并发说明

- 提交多个任务时，每个任务通过 `dashscope.VideoSynthesis.async_call` 立即返回一个 `task_id`，不阻塞 web 进程
- 一个后台协程每 `POLL_INTERVAL_SECONDS` 秒（默认 10s）批量查询所有 `PENDING/RUNNING` 任务的状态
- 状态变更通过 SSE 实时推送到前端，不需要前端轮询

## 目录结构

```
wanx-web/
├── pyproject.toml
├── .env.example
├── app/
│   ├── main.py             # FastAPI 入口 + lifespan 启动轮询
│   ├── config.py           # 环境变量
│   ├── db.py               # SQLite tasks 表
│   ├── dashscope_client.py # async_call / fetch / cancel 封装
│   ├── oss_client.py       # OSS put / delete / URL 构造
│   ├── poller.py           # 后台轮询协程 + 终态清理
│   ├── events.py           # SSE 事件分发
│   ├── routes.py           # API 路由
│   └── schemas.py
├── static/index.html       # 单页 UI
├── outputs/                # 下载到本地的结果视频
└── data/tasks.db           # SQLite（运行时生成）
```

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/tasks` | multipart：`video`、`image`、可选 `prompt` / `negative_prompt` / `resolution` / `seed` |
| GET  | `/api/tasks` | 列出所有任务 |
| GET  | `/api/tasks/{id}` | 单任务详情 |
| GET  | `/api/tasks/stream` | SSE 状态推送 |
| DELETE | `/api/tasks/{id}` | 删除任务和上传文件 |

## 切换文件托管方式

文件托管逻辑集中在 `app/oss_client.py`。要换成本地静态 + 内网穿透 / 其他对象存储 / DashScope 文件接口，改这一个模块即可，路由和轮询不动。
