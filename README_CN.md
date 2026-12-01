# Laboratory-toolbox 实验室工具箱

[English](README_EN.md) | 简体中文

## 1. 项目简介

Laboratory-toolbox 是一个面向个人科研与求职流程的本地工具集合。仓库由 **4 个相互独立的 Web 工具** 和一个可选的 **Windows 工具箱集成层** 组成：

- **000文献助手**：arXiv 论文采集、解析、分析、检索与 RAG 问答。
- **000写作助手**：基于 Markdown 的论文写作工作区，支持工程管理与 Word 导出。
- **000就业助手（JobRadar）**：多源就业信息聚合、去重、结构化与匹配评分。
- **000秋招进程管理助手**：用 Web 看板管理秋招投递记录，并与 Markdown 文件同步。
- **000实验室工具箱**：工具箱首页与启动器，通过 `tools.js` 统一拉起部分工具。

**项目建设目的**：把论文阅读、论文写作、就业信息收集和投递管理中的重复操作，集中到本机运行的 Web 界面中；每个子项目保持独立，方便单独修改、替换或关闭。

**适用人群**：研究生、科研人员、正在求职的应届生，以及希望参考本地全栈工具实现方式的开发者。

**当前仓库的发布形态**：**开源源代码分享**，不是可直接双击运行的便携式发行包。以下内容未纳入版本控制（由 `.gitignore` 排除；本地工作副本中可能仍存在）：

- 便携 Python / Node.js 运行时（`_runtime`）；
- `.venv`、`node_modules`、构建产物 `dist/`；
- 本地 Embedding 模型权重（如 `Qwen3-Embedding-0.6B`）；
- 论文 PDF、SQLite 数据库、Obsidian 笔记、采集数据；
- `.env`、Cookie、日志等本地状态文件；
- 编译后的启动器 `.exe`。

因此，首次使用需要按第 4、5 节自行安装运行环境与依赖。

## 2. 项目功能概览

| 子项目 | 技术栈 | 主要功能 | 默认端口（前端 / 后端） | 运行方式 |
| --- | --- | --- | --- | --- |
| **000文献助手** | Python、Flask、Vue 3、Vite、SQLite、FAISS | arXiv 论文抓取与增量更新；GROBID 解析 PDF；LLM 论文分析与标签；引用网络；本地 RAG 问答；RSS 订阅；论文/作者浏览 | 5173 / 6173 | 前后端分别启动 |
| **000写作助手** | Python、FastAPI、Vue 3、Vite、pandoc、python-docx | 本地论文工程目录浏览与读写；Markdown 编辑与预览；模板骨架生成；Markdown → Word 导出；工程 ZIP 导出 | 5174 / 6174 | 前后端分别启动；完整工程位于嵌套目录 |
| **000就业助手（JobRadar）** | Python、FastAPI、SQLAlchemy、Vue 3、Vite、SQLite | 多源就业信息定时采集；HTML / RSS / API / Playwright 抓取；多级去重；可选 LLM 结构化；规则匹配评分；Dashboard；Windows Toast 通知 | 5175 / 6175 | 前后端分别启动 |
| **000秋招进程管理助手** | Python、Flask、Vue 3、Vite | 读取 Markdown 投递记录；看板与时间线；拖拽修改状态；新增/编辑/删除/搜索；SSE 自动刷新；写回 Markdown | 5174 / 6174 | 独立启动，未纳入 `tools.js` |
| **000实验室工具箱** | HTML、JavaScript、C# WinForms | 工具卡片首页；读取 `tools.js`；统一启动/停止工具；局域网访问工具箱首页 | 5176 / — | 需要编译启动器或使用批处理 |

补充说明：

- **000秋招进程管理助手** 没有写入 `000实验室工具箱/tools.js`，不会被工具箱一键启动；且其默认前后端端口与 **000写作助手** 相同（5174 / 6174），同时运行前需要改端口。
- **000写作助手** 的 AI 对话（`/ai/chat`）和文献检索（`/papers/search`）在当前代码中是**后端模拟数据/模拟回复**，尚未接入真实模型或真实文献服务；工程读写、模板生成、Word 导出等本地功能是实际实现。
- **000实验室工具箱** 的 `tools.js` 在当前目录快照中只有 **000就业助手** 的启动路径与脚本能够对应；**000文献助手** 和 **000写作助手** 的启动命令存在路径不一致，详见第 7 节。

## 3. 项目目录结构

```text
Laboratory-toolbox-publish/
├── README.md                     # 导航页（中文/英文入口）
├── README_CN.md                  # 中文说明
├── README_EN.md                  # 英文说明
├── .gitignore
├── requirements-portable.txt     # 便携环境使用的完整 Python 依赖锁定清单（参考用）
├── 一键启动工具箱.bat             # 查找 tools.js 所在目录并启动工具箱启动器
├── 一键停止工具箱.bat             # 调用工具箱启动器 --stop
├── 部署说明-仿真机便携版.md       # 历史便携版部署说明（依赖 _runtime，仓库未包含）
│
├── 000实验室工具箱/               # 工具箱集成层
│   ├── index.html                # 工具箱首页
│   ├── tools.js                  # 工具清单（页面与启动器共用）
│   ├── toolbox.cs                # C# WinForms 启动器源码
│   ├── build_启动器.bat           # 用 .NET Framework csc 编译启动器
│   ├── 启动工具箱.bat             # 启动启动器；exe 不存在时回退打开 index.html
│   ├── 停止工具箱.bat             # 停止工具箱相关服务
│   ├── 端口配置.ini               # 工具箱端口及静态页面服务命令
│   └── README.md                 # 工具箱自身说明
│
├── 000文献助手/
│   ├── Back-end.py               # Flask 后端入口（默认 6173）
│   ├── main.py                   # arXiv 抓取与处理主流程
│   ├── main_today.py             # 只抓取当天论文的增量版本
│   ├── grobid_process.py         # GROBID PDF → TEI XML / Markdown
│   ├── LLM_API.py                # LLM 论文深度分析
│   ├── get_final_label.py        # 最终科研标签
│   ├── rule_filter.py            # 关键词规则初筛
│   ├── get_embedding.py          # 论文向量化
│   ├── run_rag.py                # RAG 命令行问答
│   ├── rag/                      # RAG 检索、上下文、LLM 封装
│   ├── paper_dedup/              # 论文实体归一化与去重
│   ├── my_function/              # 数据库、同步、引用网络、IEEE 下载
│   ├── backend/                  # Flask 扩展路由与服务（RSS 等）
│   ├── templates/ static/        # Flask 模板渲染资源
│   ├── Front-end/                # Vue 3 前端
│   ├── 启动/                      # 文献助手批处理启动脚本
│   ├── llm_config.json           # LLM 服务商配置模板（密钥留空）
│   └── README.md                 # 文献助手详细说明
│
├── 000写作助手/
│   ├── backend/                  # 外层副本（main.py、requirements.txt；缺少 services/）
│   ├── launcher.cs               # 启动器源码
│   ├── 启动服务.bat / 停止服务.bat
│   ├── run_backend.bat / run_frontend.bat
│   ├── 端口配置.ini / 端口配置.md
│   └── 000写作助手/               # 实际完整工程
│       ├── backend/
│       │   ├── main.py           # FastAPI 入口（默认 6174）
│       │   ├── requirements.txt
│       │   └── services/         # 模板解析、Word 导出、增量路由
│       ├── frontend/             # Vue 3 + Vite 前端
│       ├── 启动服务.bat / 停止服务.bat
│       └── 端口配置.ini
│
├── 000就业助手/
│   ├── backend/                  # FastAPI 应用、路由、模型、服务
│   ├── crawler/                  # 抓取器与信息源实现
│   ├── parser/                   # 解析、归一化、LLM 结构化
│   ├── dedup/                    # URL / Hash / 相似度去重
│   ├── scheduler/                # APScheduler 定时任务
│   ├── notification/             # Windows Toast 通知
│   ├── config/
│   │   ├── sources.yaml          # 信息源配置
│   │   ├── network.yaml          # 端口与局域网广播配置
│   │   └── profile.yaml          # 个人画像（示例内容，请按需修改）
│   ├── frontend/                 # Vue 3 + Vite Dashboard
│   ├── tests/                    # pytest 测试
│   ├── requirements.txt
│   ├── .env.example              # 环境变量模板
│   ├── docker-compose.yml        # 引用 Dockerfile，但仓库未包含该文件
│   └── README.md                 # JobRadar 详细说明
│
└── 000秋招进程管理助手/
    ├── backend/app.py            # Flask 入口（默认 6174）
    ├── frontend/                 # Vue 3 + Vite 前端
    ├── requirements.txt          # Flask==3.1.2
    ├── start_backend.bat         # 创建 .venv（如不存在）并启动后端
    ├── start_frontend.bat        # 安装前端依赖并启动 Vite
    └── README.md
```

**不在仓库中的目录/文件**（由 `.gitignore` 排除）：`_runtime/`、`_portable_build/`、`**/.venv/`、`**/node_modules/`、`**/dist/`、`**/logs/`、`**/__pycache__/`、`*.db`、`*.rar`、`*.zip`、`*.exe`、`000文献助手/paper/`、`000文献助手/vector_db/`、`000文献助手/Obsidian笔记/`、`000就业助手/data/`、`.env`、Cookie 文件等。

## 4. 环境要求

各工具依赖不同，**不要求所有工具使用同一套环境**。推荐为每个子项目单独创建虚拟环境和 `node_modules`。

| 子项目 | Python | Node.js | 其他 |
| --- | --- | --- | --- |
| 000文献助手 | 3.10+（项目 README 声明） | `^22.18.0` 或 `>=24.12.0`（`Front-end/package.json` 的 `engines`） | Docker（运行 GROBID）；RAG 需要本机可加载 Embedding 模型；向量检索需要 FAISS |
| 000写作助手 | Python 3.x（`backend/requirements.txt` 未固定最低版本） | 20.19+ 或 22.12+（Vite 7 的运行要求；项目未声明 `engines`） | `pypandoc-binary` 自带 pandoc；Word 导出另需 `python-docx` |
| 000就业助手 | 3.11+（项目 README 声明） | 18+（Vite 5） | 可选 Playwright Chromium；可选 Windows Toast |
| 000秋招进程管理助手 | Python 3.x（仅固定 `Flask==3.1.2`） | 18+（Vite 6） | 无 |
| 000实验室工具箱 | 无独立 Python 依赖 | 无独立 Node 依赖 | Windows + .NET Framework 4.x `csc.exe`（仅重新编译启动器时需要） |

**操作系统**：项目主要由 Windows 批处理、C# 启动器和 `.exe` 组成，Windows 10/11 是主要使用环境。后端与前端理论上可在 macOS / Linux 手动运行，但仓库中的 `.bat`、`.exe`、`csc` 构建流程不可直接跨平台使用。

## 5. 安装与配置

### 5.1 000文献助手

项目**没有提供独立的 `requirements.txt`**。以下依赖来自源码导入与项目 README；版本可参考根目录 `requirements-portable.txt` 的锁定清单，或按实际环境选择兼容版本。

```bash
cd 000文献助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install flask requests beautifulsoup4 lxml feedparser numpy matplotlib tqdm

# 可选：RAG / 向量检索
pip install torch transformers faiss-cpu
```

前端：

```bash
cd 000文献助手/Front-end
npm install
```

配置：

1. **LLM**：编辑 `000文献助手/llm_config.json`，在 `providers.<provider>.api_key` 填入密钥；也可用环境变量覆盖：

   ```bash
   set LLM_API_KEY=your-key
   set LLM_API_BASE=https://api.deepseek.com/v1
   set LLM_MODEL=deepseek-chat
   ```

2. **自建模型服务（可选）**：编辑 `000文献助手/server_config.py` 的 `SERVER_HOST`、端口或模型名；留空则不启用。

3. **GROBID**：PDF 解析需要单独启动 GROBID 容器：

   ```bash
   docker run -d -p 8070:8070 lfoppiano/grobid:0.8.1
   ```

4. **Embedding 模型**：`Qwen3-Embedding-0.6B` **不在仓库中**，RAG / 向量化功能需要自行下载并放到 `000文献助手/Qwen3-Embedding-0.6B/`（或按代码中的模型路径调整）。

### 5.2 000写作助手

**完整可运行工程位于 `000写作助手/000写作助手/`**。外层 `000写作助手/backend/` 是缺少 `services/` 包的重复副本，直接运行会因导入失败而无法启动；请使用嵌套目录。

后端：

```bash
cd 000写作助手/000写作助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r backend/requirements.txt
```

前端：

```bash
cd 000写作助手/000写作助手/frontend
npm install
```

配置：

- 在 `000写作助手/000写作助手/.env` 中设置端口（该文件未纳入仓库，如不存在请新建）：

  ```ini
  FRONTEND_PORT=5174
  BACKEND_PORT=6174
  ```

- `VITE_LITERATURE_API`、`VITE_LIT_FRONTEND_URL`、`VITE_BACKEND_API` 可在需要跨工具跳转时填写；未设置时前端使用默认代理地址。
- 修改 `BACKEND_PORT` 后，还需同步修改 `frontend/vite.config.ts` 中 `/paperapi` 的代理目标（默认 `http://127.0.0.1:6174`；`/lit` 默认代理到 6173），或在 `.env` 中把 `VITE_BACKEND_API` 指向新地址；否则前端仍会请求旧端口。
- 当前 **AI 对话** 与 **文献检索** 为后端 mock，不需要配置模型密钥；后续接入真实模型时需要修改后端实现。
- Word 导出依赖 `pypandoc-binary`，模板要求从工程内的 `模板要求.json` 等 JSON 文件读取。

### 5.3 000就业助手（JobRadar）

```bash
cd 000就业助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt

# 复制环境变量模板
copy .env.example .env      # Windows
# cp .env.example .env      # macOS / Linux
```

前端：

```bash
cd 000就业助手/frontend
npm install
```

配置：

- `.env`：设置 `DATABASE_URL`、可选的 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`。不配置 LLM 时使用规则解析，功能仍可运行。
- 后端端口以 `config/network.yaml` 的 `server.port` 为准；只有该文件缺少 `port` 时，才会回退到 `.env` 的 `BACKEND_PORT`。前端开发端口由 `frontend/vite.config.ts` 固定为 5175，`.env` 中的 `FRONTEND_PORT` 不会改变 Vite 端口。
- `.env.example` 中的 `BACKEND_PORT=8000` / `FRONTEND_PORT=5173` 是旧示例；复制后不会覆盖 `network.yaml` 的 6175，也不会改变 Vite 的 5175。
- `config/network.yaml`：`broadcast: true` 时后端监听 `0.0.0.0`，同一 WiFi 设备可访问；否则仅本机。
- `config/sources.yaml`：信息源列表；仓库中的 `dlmu`、`campus_recruit_hub` 等条目是**项目作者的实际配置示例**，使用前请检查并替换成自己的信息源。
- `config/profile.yaml`：个人画像与匹配规则；仓库中的专业、目标公司、城市等同样是**示例内容**，请按需修改。
- Playwright 抓取（可选）：

  ```bash
  pip install playwright
  playwright install chromium
  ```

### 5.4 000秋招进程管理助手

```bash
cd 000秋招进程管理助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

前端：

```bash
cd 000秋招进程管理助手/frontend
npm install
```

配置：

- 后端启动时读取项目根目录的 `config.json`；文件不存在时使用 `backend/app.py` 中的 `DEFAULT_MARKDOWN`。
- `config.json` 会在页面中保存配置或通过「浏览...」选择 Markdown 文件时写入/更新，无需手工创建。
- 默认 Markdown 路径写在 `backend/app.py` 的 `DEFAULT_MARKDOWN` 中，可按需修改。

### 5.5 000实验室工具箱

工具箱本身不需要安装 Python / Node 依赖，但统一启动其余工具时需要它们可用。

重新编译启动器（Windows）：

```bat
cd 000实验室工具箱
build_启动器.bat
```

该脚本调用 Windows 自带的 `.NET Framework` 编译器 `csc.exe` 生成 `工具箱启动器.exe`。仓库不包含编译后的 `.exe`。

工具清单在 `000实验室工具箱/tools.js` 中维护；新增工具时复制现有条目并修改字段即可。字段含义见该文件顶部注释。

## 6. 运行方法

### 6.1 各工具手动启动

| 工具 | 后端命令 | 前端命令 | 访问地址 |
| --- | --- | --- | --- |
| 000文献助手 | `cd 000文献助手 && python Back-end.py` | `cd 000文献助手/Front-end && npm run dev` | http://localhost:5173 |
| 000写作助手 | `cd 000写作助手/000写作助手/backend && python main.py` | `cd 000写作助手/000写作助手/frontend && npm run dev` | http://localhost:5174 |
| 000就业助手 | `cd 000就业助手 && python backend/main.py` | `cd 000就业助手/frontend && npm run dev` | http://localhost:5175 |
| 000秋招进程管理助手 | `cd 000秋招进程管理助手 && python backend/app.py` | `cd 000秋招进程管理助手/frontend && npm run dev` | http://localhost:5174（或构建后访问 6174） |
| 000实验室工具箱 | — | — | http://localhost:5176（启动器运行时） |

补充：

- 000就业助手使用 `python backend/main.py` 时，端口来自 `config/network.yaml`（默认 6175）。直接用 `uvicorn backend.main:app --reload` 启动会绕过该入口，使用 uvicorn 默认的 `127.0.0.1:8000`；若要用 uvicorn，请显式传入 `--host` / `--port`（例如 `--port 6175`）。
- 000秋招进程管理助手构建前端后，Flask 会从 `frontend/dist/` 提供页面，可只启动后端并访问 http://127.0.0.1:6174；开发模式则前后端分别启动。
- 000文献助手后端默认端口为 **6173**（代码中读取 `BACKEND_PORT`）；子项目 README 中出现的 `5000` 是旧版说明，以代码为准。
- 000就业助手子项目 README 中的 `8000` 对应 uvicorn 默认端口/旧示例；`python backend/main.py` 实际使用 `config/network.yaml` 的 6175。

### 6.2 批处理脚本说明

| 脚本 | 作用 | 当前仓库可用性 |
| --- | --- | --- |
| `一键启动工具箱.bat` | 查找包含 `tools.js` 的目录，启动其中第一个 `.exe` 并传入 `--start` | 需要先编译启动器 |
| `一键停止工具箱.bat` | 对同一启动器传入 `--stop` | 需要先编译启动器 |
| `000实验室工具箱/启动工具箱.bat` | 打开启动器 GUI；找不到 `.exe` 时回退打开 `index.html` | 可直接打开静态首页，但无法拉起服务 |
| `000实验室工具箱/build_启动器.bat` | 用 `csc.exe` 重新编译 `工具箱启动器.exe` | Windows 可用 |
| 各工具的 `启动服务.bat` / `停止服务.bat` | 读取 `端口配置.ini`，分别启动/停止前后端 | 依赖 `_runtime` 的部分需要修改路径 |
| 各工具的 `run_backend.bat` / `run_frontend.bat` | 调用 `..\_runtime\python\python.exe` 或 `..\_runtime\node\...\npm.cmd` | **仓库不包含 `_runtime`，不能直接运行**；请改用手动命令或修改脚本 |
| `000秋招进程管理助手/start_backend.bat` | 自动创建 `.venv` 并安装 `requirements.txt`，再启动后端 | 使用系统 Python，可直接运行 |
| `000秋招进程管理助手/start_frontend.bat` | 首次自动 `npm install`，再启动 Vite | 可直接运行 |

> **重要**：`000文献助手/启动/` 下的脚本使用 `%~dp0Front-end`、`%~dp0Back-end.py`、`..\_runtime` 等相对路径，与当前目录层级不匹配；`000写作助手` 外层脚本指向的 `frontend/` 也不存在。这些脚本来自便携版布局，在源码仓库中需要手动调整后使用。
>
> 另外，`000实验室工具箱/端口配置.ini` 中的静态页面服务命令同样指向 `..\_runtime\python\python.exe`。在源码环境中，请把它改为系统 Python（例如 `python -m http.server {PORT} --bind 0.0.0.0`），或直接双击 `index.html` 浏览工具箱首页。

## 7. 注意事项与已知限制

### 7.1 未纳入版本控制的内容

以下内容被 `.gitignore` 排除，不会出现在 Git 仓库中；本地工作副本可能保留这些文件。

- **运行时**：`_runtime` 便携 Python / Node.js 未纳入。
- **依赖目录**：`.venv`、`node_modules` 未包含。
- **模型权重**：`Qwen3-Embedding-0.6B`、`.safetensors` 等未包含。
- **数据**：论文 PDF、`paper/`、`vector_db/`、`Obsidian笔记/`、SQLite 数据库、JobRadar 采集数据均未包含。
- **密钥与本地状态**：`.env`、Cookie、日志、缓存未包含。
- **编译产物**：`.exe`、`dist/` 未包含，需要本地构建。

### 7.2 密钥与隐私

- 各工具需要用户自行申请 LLM / Embedding 服务密钥，并写入 `.env` 或 `llm_config.json`。
- 仓库的 `.gitignore` 已排除 `**/.env`、`**/.env.*`（保留 `.env.example`）、Cookie 文件、数据库和日志。
- 提交前请自行确认没有把真实密钥、个人投递记录、论文库或实验数据加入暂存区。
- `000就业助手/config/profile.yaml` 与 `config/sources.yaml` 中的学校、专业、目标公司、城市等是项目作者的示例配置，使用时请检查是否需要替换。

### 7.3 已知功能/集成限制（以当前代码为准）

1. **写作助手的 AI 与文献检索是 mock**：`/ai/chat` 返回固定的模拟回复，`/papers/search` 返回内置的 mock 文献列表。真实模型接入尚未实现。
2. **写作助手存在重复目录层**：外层 `000写作助手/backend/` 缺少 `services/`，不能独立运行；完整工程在 `000写作助手/000写作助手/`。
3. **工具箱 `tools.js` 路径不一致**：
   - `000就业助手` 的 `run_backend.bat` / `run_frontend.bat` 位于预期位置，路径匹配（脚本内部仍依赖仓库未包含的 `_runtime`）；
   - `000文献助手` 的脚本位于 `启动/` 子目录，且 `tools.js` 指向的 `run_backend.bat` / `run_frontend.bat` 不在项目根目录；
   - `000写作助手` 的 `tools.js` 期望 `000写作助手/frontend`，但该目录只存在于嵌套的 `000写作助手/000写作助手/frontend`。
   因此当前快照的一键启动不保证能拉起全部三个工具，建议手动启动或先修正脚本路径。
4. **端口冲突**：000写作助手与 000秋招进程管理助手默认都使用前端 5174、后端 6174；同时运行时需要修改其中一个项目的端口。修改 000写作助手的 `BACKEND_PORT` 后，还必须同步修改 `frontend/vite.config.ts` 的 `/paperapi` 代理目标（或设置 `VITE_BACKEND_API`），否则前端仍会请求 6174。
5. **文献助手子项目 README 的端口已过时**：README 写后端 5000，代码默认 6173。
6. **就业助手 Docker 配置不完整**：`docker-compose.yml` 引用了 `Dockerfile`，但仓库未包含该文件，不能直接 `docker compose up`。
7. **Windows 专属能力**：C# 启动器、`.bat`、Windows Toast 通知、`explorer.exe` 打开目录等仅在 Windows 上可用。
8. **未验证的跨平台运行**：本项目未在 macOS / Linux 上做完整运行验证；手动启动前后端理论上可行，但相关脚本与桌面通知功能不保证可用。
9. **无自动化测试覆盖所有工具**：000就业助手包含 pytest 测试，000文献助手的 `paper_dedup` 包含部分测试；其他工具未提供统一测试套件。README 不声称所有功能已测试通过。

### 7.4 局域网与防火墙

- 文献助手、写作助手、就业助手的 Vite 前端可以通过 `--host 0.0.0.0` 广播到局域网；后端默认只监听 `127.0.0.1`，由前端代理访问。
- 工具箱首页不是 Vite 应用，而是由 `端口配置.ini` 中的 `python -m http.server ... --bind 0.0.0.0` 命令提供；源码环境需要把该命令中的 `_runtime` 路径改为系统 Python。
- 秋招进程管理助手的 `npm run dev` 脚本绑定 `127.0.0.1`，默认不广播到局域网。
- 手机或其他设备无法访问时，检查 Windows 防火墙是否放行 `node.exe` / `python.exe` 的入站连接，并确认设备在同一 WiFi。

## 8. 后续计划

仓库目前**没有公开的正式路线图**。从代码中可确认的待完善点包括（仅作现状记录，不代表承诺）：

- 000写作助手接入真实 LLM 对话与真实文献检索，替换 `/ai/chat`、`/papers/search` 的 mock 实现；
- 统一 `000实验室工具箱/tools.js` 与各工具实际脚本路径；
- 为 000文献助手补充独立的 `requirements.txt`；
- 为 000就业助手补充 `Dockerfile`，使 `docker-compose.yml` 可用；
- 统一各工具的开发端口，避免 000写作助手与 000秋招进程管理助手冲突。

## 9. 免责声明与开源说明

- 本项目主要用于**个人学习、科研与效率提升**，不提供任何形式的可用性、准确性或安全性担保。
- 使用 arXiv、GROBID、OpenAI-compatible LLM 服务、Qwen Embedding 模型、各招聘网站等第三方服务时，请遵守其服务条款、访问频率限制与许可协议。
- 论文 PDF、数据库、笔记和采集数据可能涉及版权或隐私，仓库刻意不包含这些内容；请勿将不适合公开的数据提交到公共仓库。
- 仓库当前**未包含 `LICENSE` 文件**。在作者明确添加许可证之前，默认保留所有权利；如需复用、分发或商用，请先联系仓库作者确认授权。
- 如果发现仓库中误包含了密钥、个人信息或受限资料，请通过 GitHub Issue 或仓库作者联系方式告知，以便及时移除。
