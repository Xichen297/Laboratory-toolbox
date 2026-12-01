# JobRadar 就业情报助手

本地就业信息自动聚合系统。自动定时采集多个就业信息源（学校就业网、企业招聘官网、宣讲会页面等），统一解析、去重、AI 结构化、个人匹配评分，并在本地 Web Dashboard 中集中浏览。

## 1. 项目介绍

```text
多个就业信息网站
    ↓ 自动定时采集 (APScheduler)
网页解析 / RSS / API / Playwright
    ↓ 统一数据结构 (RawJob / RawEvent)
信息清洗 / 归一化 (Normalizer)
    ↓ 多级去重 (URL / Hash / 模糊匹配)
AI 结构化解析 (可选，OpenAI-compatible)
    ↓ 岗位分类 + 宣讲会分类
个人匹配度评分 (规则评分)
    ↓ SQLite 数据库
本地 Web Dashboard (Vue3 + Element Plus)
    ↓ 桌面通知 (Windows Toast)
```

**当前版本已完成（v0.1.0）**：完整闭环可运行。使用 `DemoSource` 生成模拟数据打通「抓取 → 解析 → 去重 → 匹配 → 入库 → Dashboard」全流程。真实信息源通过配置或新增 `crawler/sources/xxx.py` 接入。

## 2. 技术架构

| 层 | 技术 |
|----|------|
| 后端 | Python 3.11+ / FastAPI / SQLAlchemy / Pydantic |
| 爬虫 | httpx / requests / BeautifulSoup4 / lxml / feedparser / Playwright |
| 调度 | APScheduler |
| 数据 | SQLite |
| 去重 | hashlib / RapidFuzz |
| AI | OpenAI-compatible API（可选，不绑定供应商）|
| 前端 | Vue 3 / Vite / TypeScript / Element Plus |
| 日志 | Loguru |
| 通知 | Windows Toast（可选）|

## 3. 环境要求

- Python 3.11+
- Node.js 18+（前端构建）
- Windows / macOS / Linux

## 4. 安装

```bash
# 1. 创建虚拟环境
python -m venv .venv

# 2. 激活（Windows）
.venv\Scripts\activate
# 或 (macOS/Linux)
source .venv/bin/activate

# 3. 安装后端依赖
pip install -r requirements.txt

# 4. (可选) 安装 Playwright 浏览器内核
pip install playwright
playwright install chromium

# 5. 安装前端依赖
cd frontend
npm install
cd ..
```

## 5. 配置

```bash
# 复制环境变量模板
cp .env.example .env
```

编辑 `.env`：

```ini
DATABASE_URL=sqlite:///./data/jobradar.db
LLM_BASE_URL=        # 可选
LLM_API_KEY=         # 可选
LLM_MODEL=           # 可选
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
```

信息源配置见 [`config/sources.yaml`](config/sources.yaml)。

网络与服务配置（是否广播到 WiFi、端口）见 [`config/network.yaml`](config/network.yaml)：

```yaml
server:
  broadcast: false      # true = 广播到局域网(WiFi)，手机/其他设备可访问
  host: 127.0.0.1       # 监听地址
  port: 8000            # 后端端口
  frontend_port: 5173   # 前端端口

sources: []             # 额外的网络信息源（与 sources.yaml 合并）
```

将 `broadcast` 改为 `true` 后重启，同一 WiFi 下设备可通过 `http://<本机IP>:8000` 访问。

## 6. 启动后端

```bash
# 方式一：直接运行
python backend/main.py

# 方式二：uvicorn
uvicorn backend.main:app --reload
```

后端默认运行在 `http://127.0.0.1:8000`，API 文档见 `http://127.0.0.1:8000/docs`。

## 7. 启动前端

```bash
# 开发模式（热更新，代理到后端）
cd frontend
npm run dev
# 访问 http://localhost:5173

# 生产构建（构建后由后端直接托管）
npm run build
# 然后访问 http://127.0.0.1:8000/
```

## 8. 添加新的信息源

### 方式一：修改配置（推荐，适用于通用 HTML/RSS/API）

编辑 `config/sources.yaml`，添加条目：

```yaml
sources:
  - id: my_school
    name: 我的学校就业网
    enabled: true
    type: html              # html / rss / api / playwright / demo
    url: https://example.com/jobs
    interval: 30            # 分钟
    category: 校招
    config:
      list_selector: ".job-list li"
      title_selector: "a.title"
      link_selector: "a.title"
      date_selector: "span.date"
      base_url: https://example.com
```

### 方式二：自定义爬虫（适用于复杂网站）

新建 `crawler/sources/my_source.py`：

```python
from crawler.base import BaseSource
from parser.schemas import RawJob

class MySourceSource(BaseSource):
    type = "my_source"

    async def fetch(self):
        # 抓取并返回 list[RawJob | RawEvent]
        ...
```

然后在 `config/sources.yaml` 中设置 `type: my_source` 即可自动加载。

## 9. 配置 LLM

设置 `.env` 中的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`，支持任何 OpenAI-compatible 接口（OpenAI / DeepSeek / 通义 / Moonshot / 本地 Ollama 等）。

不配置 LLM 时，系统使用规则解析，不影响使用。

## 10. 配置个人画像

编辑 [`config/profile.yaml`](config/profile.yaml) 或在 Dashboard 设置页修改：

```yaml
degree: [硕士]
majors: [通信, 计算机, 人工智能]
target_companies: [华为, 海力士, 小米, 中兴]
target_positions: [AI Infra, 算子开发, 大模型, AI算法, 通信算法]
locations: [深圳, 上海, 北京, 苏州, 济南]
```

匹配评分规则：目标公司 +30 / 目标岗位 +30 / 专业匹配 +20 / 学历匹配 +10 / 地点匹配 +10。

## 11. 手动执行爬取

```bash
# 通过 API 触发
curl -X POST http://127.0.0.1:8000/api/crawl
```

或在 Dashboard 点击「手动抓取」按钮。

## 12. 定时任务

调度器在启动时自动运行（默认每 30 分钟 + 每天 8:00）。可修改 `backend/main.py` 中的 `start_scheduler(interval_minutes=30, daily_hour=8)`。

## 13. 测试

```bash
pytest tests/ -v
```

## 14. 常见问题

- **端口被占用**：修改 `.env` 中的 `BACKEND_PORT`。
- **前端 404**：需先 `npm run build` 生成 `frontend/dist/`。
- **中文乱码**：确认 `.env` 与 YAML 文件均为 UTF-8 编码。
- **LLM 解析失败**：系统自动回退规则解析，不会丢失信息。
- **Playwright 报错**：运行 `playwright install chromium` 安装浏览器内核。
