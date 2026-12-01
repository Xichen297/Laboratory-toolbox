# Laboratory-toolbox

English | [简体中文](README_CN.md)

## 1. Overview

Laboratory-toolbox is a collection of local-first tools for personal research and job-hunting workflows. The repository contains **four independent web tools** plus an optional **Windows toolbox integration layer**:

- **000文献助手 (Literature Assistant)**: arXiv paper collection, parsing, analysis, search, and RAG question answering.
- **000写作助手 (Writing Assistant)**: a Markdown-based paper-writing workspace with project management and Word export.
- **000就业助手 / JobRadar (Job Assistant)**: multi-source job posting aggregation, deduplication, structured extraction, and matching scores.
- **000秋招进程管理助手 (Autumn Recruitment Tracker)**: a web board for managing application records and syncing them with a Markdown file.
- **000实验室工具箱 (Toolbox Launcher)**: a landing page and launcher that starts selected tools listed in `tools.js`.

**Purpose**: bring repetitive tasks in paper reading, paper writing, job-information collection, and application tracking into local web interfaces. Each subproject remains independent so it can be modified, replaced, or stopped separately.

**Intended users**: graduate students, researchers, graduating students currently job hunting, and developers interested in local full-stack tool implementations.

**Distribution model**: this repository is a **source-code release**, not a ready-to-run portable bundle. The following items are **not tracked** by Git (excluded via `.gitignore`); they may still exist in a local working copy:

- the portable Python / Node.js runtime (`_runtime`);
- `.venv`, `node_modules`, or built `dist/` output;
- local embedding model weights such as `Qwen3-Embedding-0.6B`;
- paper PDFs, SQLite databases, Obsidian notes, or crawled data;
- `.env`, cookies, logs, or other local state;
- compiled launcher `.exe` files.

A fresh clone therefore requires installing the runtime and dependencies described in Sections 4 and 5.

## 2. Feature Overview

| Subproject | Stack | Main features | Default ports (frontend / backend) | How it runs |
| --- | --- | --- | --- | --- |
| **000文献助手** | Python, Flask, Vue 3, Vite, SQLite, FAISS | arXiv crawling and incremental updates; GROBID PDF parsing; LLM analysis and labels; citation network; local RAG Q&A; RSS subscription; paper/author browsing | 5173 / 6173 | Frontend and backend started separately |
| **000写作助手** | Python, FastAPI, Vue 3, Vite, pandoc, python-docx | Local paper-project browsing and file I/O; Markdown editing and preview; template scaffolding; Markdown → Word export; project ZIP export | 5174 / 6174 | Frontend and backend started separately; the complete project is in a nested directory |
| **000就业助手 (JobRadar)** | Python, FastAPI, SQLAlchemy, Vue 3, Vite, SQLite | Scheduled multi-source crawling; HTML / RSS / API / Playwright sources; multi-stage deduplication; optional LLM extraction; rule-based profile matching; dashboard; Windows Toast notifications | 5175 / 6175 | Frontend and backend started separately |
| **000秋招进程管理助手** | Python, Flask, Vue 3, Vite | Reads a Markdown application log; kanban and timeline views; drag-and-drop status changes; create/edit/delete/search; SSE refresh; writes back to Markdown | 5174 / 6174 | Runs independently; not listed in `tools.js` |
| **000实验室工具箱** | HTML, JavaScript, C# WinForms | Tool-card landing page; reads `tools.js`; starts/stops tools; serves the page over the local network | 5176 / — | Requires a compiled launcher or batch scripts |

Notes:

- **000秋招进程管理助手** is not registered in `000实验室工具箱/tools.js`, so the toolbox does not start it. Its default frontend/backend ports (5174 / 6174) also collide with **000写作助手**; change one project's ports before running both.
- In **000写作助手**, the AI chat endpoint (`/ai/chat`) and paper search endpoint (`/papers/search`) currently return **mock responses / mock data**. They are not connected to a real model or a real literature service. Project file I/O, template generation, and Word export are implemented.
- In the current directory snapshot, **000实验室工具箱**'s `tools.js` only matches the actual startup paths for **000就业助手**. The commands for **000文献助手** and **000写作助手** point to locations that do not match the current layout. See Section 7.

## 3. Repository Layout

```text
Laboratory-toolbox-publish/
├── README.md                     # Navigation page (Chinese/English entry points)
├── README_CN.md                  # Chinese documentation
├── README_EN.md                  # English documentation
├── .gitignore
├── requirements-portable.txt     # Full locked Python dependency list used by the portable build (reference only)
├── 一键启动工具箱.bat             # Finds the directory containing tools.js and starts the toolbox launcher
├── 一键停止工具箱.bat             # Invokes the toolbox launcher with --stop
├── 部署说明-仿真机便携版.md       # Historical portable-deployment notes (requires _runtime, not included)
│
├── 000实验室工具箱/               # Toolbox integration layer
│   ├── index.html                # Toolbox landing page
│   ├── tools.js                  # Tool manifest shared by the page and the launcher
│   ├── toolbox.cs                # C# WinForms launcher source
│   ├── build_启动器.bat           # Rebuilds the launcher with the .NET Framework csc compiler
│   ├── 启动工具箱.bat             # Starts the launcher; falls back to index.html if the exe is missing
│   ├── 停止工具箱.bat             # Stops toolbox-related services
│   ├── 端口配置.ini               # Toolbox port and static-file server command
│   └── README.md                 # Toolbox-specific notes
│
├── 000文献助手/
│   ├── Back-end.py               # Flask backend entry point (default 6173)
│   ├── main.py                   # arXiv crawling and processing pipeline
│   ├── main_today.py             # Incremental variant that only crawls today's papers
│   ├── grobid_process.py         # GROBID PDF → TEI XML / Markdown
│   ├── LLM_API.py                # LLM-based paper analysis
│   ├── get_final_label.py        # Final research labels
│   ├── rule_filter.py            # Keyword rule pre-filter
│   ├── get_embedding.py          # Paper vectorization
│   ├── run_rag.py                # CLI entry point for RAG Q&A
│   ├── rag/                      # Retrieval, context building, LLM wrapper
│   ├── paper_dedup/              # Paper entity normalization and deduplication
│   ├── my_function/              # Database, sync, citation network, IEEE downloader
│   ├── backend/                  # Flask extension routes and services (RSS, etc.)
│   ├── templates/ static/        # Flask template-rendering assets
│   ├── Front-end/                # Vue 3 frontend
│   ├── 启动/                      # Literature-assistant batch scripts
│   ├── llm_config.json           # LLM provider template (keys empty)
│   └── README.md                 # Detailed literature-assistant documentation
│
├── 000写作助手/
│   ├── backend/                  # Outer duplicate (main.py, requirements.txt; no services/)
│   ├── launcher.cs               # Launcher source
│   ├── 启动服务.bat / 停止服务.bat
│   ├── run_backend.bat / run_frontend.bat
│   ├── 端口配置.ini / 端口配置.md
│   └── 000写作助手/               # Complete, runnable project
│       ├── backend/
│       │   ├── main.py           # FastAPI entry point (default 6174)
│       │   ├── requirements.txt
│       │   └── services/         # Template parsing, Word export, additional routes
│       ├── frontend/             # Vue 3 + Vite frontend
│       ├── 启动服务.bat / 停止服务.bat
│       └── 端口配置.ini
│
├── 000就业助手/
│   ├── backend/                  # FastAPI app, routes, models, services
│   ├── crawler/                  # Crawlers and source implementations
│   ├── parser/                   # Parsing, normalization, optional LLM extraction
│   ├── dedup/                    # URL / hash / similarity deduplication
│   ├── scheduler/                # APScheduler jobs
│   ├── notification/             # Windows Toast notifications
│   ├── config/
│   │   ├── sources.yaml          # Job-source configuration
│   │   ├── network.yaml          # Ports and LAN broadcasting
│   │   └── profile.yaml          # Personal matching profile (example content; edit as needed)
│   ├── frontend/                 # Vue 3 + Vite dashboard
│   ├── tests/                    # pytest tests
│   ├── requirements.txt
│   ├── .env.example              # Environment-variable template
│   ├── docker-compose.yml        # References a Dockerfile that is not included
│   └── README.md                 # Detailed JobRadar documentation
│
└── 000秋招进程管理助手/
    ├── backend/app.py            # Flask entry point (default 6174)
    ├── frontend/                 # Vue 3 + Vite frontend
    ├── requirements.txt          # Flask==3.1.2
    ├── start_backend.bat         # Creates .venv if needed, then starts the backend
    ├── start_frontend.bat        # Installs frontend dependencies, then starts Vite
    └── README.md
```

**Not included in the repository** (excluded by `.gitignore`): `_runtime/`, `_portable_build/`, `**/.venv/`, `**/node_modules/`, `**/dist/`, `**/logs/`, `**/__pycache__/`, `*.db`, `*.rar`, `*.zip`, `*.exe`, `000文献助手/paper/`, `000文献助手/vector_db/`, `000文献助手/Obsidian笔记/`, `000就业助手/data/`, `.env`, cookie files, and similar local artifacts.

## 4. Requirements

The tools have different dependency sets. **They do not need to share one environment**; use a separate virtual environment and `node_modules` for each subproject.

| Subproject | Python | Node.js | Other |
| --- | --- | --- | --- |
| 000文献助手 | 3.10+ (stated in its README) | `^22.18.0` or `>=24.12.0` (`engines` in `Front-end/package.json`) | Docker for GROBID; a locally loadable embedding model for RAG; FAISS for vector search |
| 000写作助手 | Python 3.x (`backend/requirements.txt` does not pin a minimum) | 20.19+ or 22.12+ (Vite 7 runtime requirement; no `engines` field in this project) | `pypandoc-binary` bundles pandoc; Word export also needs `python-docx` |
| 000就业助手 | 3.11+ (stated in its README) | 18+ (Vite 5) | Optional Playwright Chromium; optional Windows Toast |
| 000秋招进程管理助手 | Python 3.x (only `Flask==3.1.2` is pinned) | 18+ (Vite 6) | None |
| 000实验室工具箱 | No dedicated Python dependency | No dedicated Node dependency | Windows with .NET Framework 4.x `csc.exe` (only needed to rebuild the launcher) |

**Operating system**: the project is built around Windows batch files, a C# launcher, and `.exe` files, so Windows 10/11 is the primary environment. The backends and frontends can in principle be run manually on macOS / Linux, but the `.bat`, `.exe`, and `csc` build flow is not cross-platform.

## 5. Installation and Configuration

### 5.1 000文献助手

The project **does not provide a standalone `requirements.txt`**. The dependencies below are derived from source imports and the project README. For pinned versions, see the root `requirements-portable.txt`; otherwise choose versions compatible with your environment.

```bash
cd 000文献助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install flask requests beautifulsoup4 lxml feedparser numpy matplotlib tqdm

# Optional: RAG / vector search
pip install torch transformers faiss-cpu
```

Frontend:

```bash
cd 000文献助手/Front-end
npm install
```

Configuration:

1. **LLM**: edit `000文献助手/llm_config.json` and fill `providers.<provider>.api_key`. Environment variables override the file:

   ```bash
   set LLM_API_KEY=your-key
   set LLM_API_BASE=https://api.deepseek.com/v1
   set LLM_MODEL=deepseek-chat
   ```

2. **Self-hosted model service (optional)**: edit `SERVER_HOST`, ports, or model names in `000文献助手/server_config.py`. Leave `SERVER_HOST` empty to disable it.

3. **GROBID**: PDF parsing requires a separate GROBID container:

   ```bash
   docker run -d -p 8070:8070 lfoppiano/grobid:0.8.1
   ```

4. **Embedding model**: `Qwen3-Embedding-0.6B` is **not included**. RAG and vectorization require downloading it and placing it under `000文献助手/Qwen3-Embedding-0.6B/` (or adjusting the model path in the code).

### 5.2 000写作助手

**The complete runnable project is `000写作助手/000写作助手/`.** The outer `000写作助手/backend/` is a duplicate without the `services/` package; running it directly fails on import. Use the nested directory.

Backend:

```bash
cd 000写作助手/000写作助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r backend/requirements.txt
```

Frontend:

```bash
cd 000写作助手/000写作助手/frontend
npm install
```

Configuration:

- Set ports in `000写作助手/000写作助手/.env` (the file is not tracked by the repository; create it if it does not exist), following the existing variable format:

  ```ini
  FRONTEND_PORT=5174
  BACKEND_PORT=6174
  ```

- `VITE_LITERATURE_API`, `VITE_LIT_FRONTEND_URL`, and `VITE_BACKEND_API` can be filled in if cross-tool links are needed; otherwise the frontend uses its default proxy addresses.
- After changing `BACKEND_PORT`, also update the `/paperapi` proxy target in `frontend/vite.config.ts` (default `http://127.0.0.1:6174`; `/lit` targets 6173) or set `VITE_BACKEND_API` to the new address; otherwise the frontend keeps calling the old port.
- **AI chat** and **paper search** are currently mocks and require no model key. Connecting them to real services requires backend changes.
- Word export uses `pypandoc-binary` and reads formatting rules from project JSON files such as `模板要求.json`.

### 5.3 000就业助手 (JobRadar)

```bash
cd 000就业助手
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt

# Copy the environment template
copy .env.example .env      # Windows
# cp .env.example .env      # macOS / Linux
```

Frontend:

```bash
cd 000就业助手/frontend
npm install
```

Configuration:

- `.env`: set `DATABASE_URL` and optional `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`. Without an LLM, rule-based parsing still works.
- The backend port comes from `server.port` in `config/network.yaml`; the `.env` `BACKEND_PORT` is only a fallback when that YAML file has no `port`. The frontend dev port is hardcoded to 5175 in `frontend/vite.config.ts`; `FRONTEND_PORT` in `.env` does not change the Vite port.
- `BACKEND_PORT=8000` / `FRONTEND_PORT=5173` in `.env.example` are older examples: copying them neither overrides the 6175 value in `network.yaml` nor changes Vite's 5175 port.
- `config/network.yaml`: with `broadcast: true` the backend listens on `0.0.0.0`, allowing other devices on the same Wi-Fi to connect; otherwise it binds to localhost.
- `config/sources.yaml`: job sources. Entries such as `dlmu` and `campus_recruit_hub` are the **original author's configuration examples**; review and replace them before use.
- `config/profile.yaml`: personal matching profile. Majors, target companies, and cities are also **example content**; edit as needed.
- Playwright sources (optional):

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

Frontend:

```bash
cd 000秋招进程管理助手/frontend
npm install
```

Configuration:

- At startup, the backend reads `config.json` from the project root; if the file is absent, it falls back to `DEFAULT_MARKDOWN` in `backend/app.py`.
- `config.json` is written or updated when the user saves the configuration or selects a Markdown file through the browse button; it does not need to be created manually.
- The default Markdown path is defined by `DEFAULT_MARKDOWN` in `backend/app.py` and can be changed.

### 5.5 000实验室工具箱

The toolbox itself needs no Python or Node dependencies, but the tools it launches do.

Rebuild the launcher (Windows):

```bat
cd 000实验室工具箱
build_启动器.bat
```

The script invokes `csc.exe` from the built-in .NET Framework to produce `工具箱启动器.exe`. The repository does not include the compiled `.exe`.

The tool manifest lives in `000实验室工具箱/tools.js`. To add a tool, copy an existing entry and adjust its fields; field descriptions are at the top of the file.

## 6. Running the Tools

### 6.1 Manual Startup

| Tool | Backend command | Frontend command | URL |
| --- | --- | --- | --- |
| 000文献助手 | `cd 000文献助手 && python Back-end.py` | `cd 000文献助手/Front-end && npm run dev` | http://localhost:5173 |
| 000写作助手 | `cd 000写作助手/000写作助手/backend && python main.py` | `cd 000写作助手/000写作助手/frontend && npm run dev` | http://localhost:5174 |
| 000就业助手 | `cd 000就业助手 && python backend/main.py` | `cd 000就业助手/frontend && npm run dev` | http://localhost:5175 |
| 000秋招进程管理助手 | `cd 000秋招进程管理助手 && python backend/app.py` | `cd 000秋招进程管理助手/frontend && npm run dev` | http://localhost:5174 (or 6174 after building) |
| 000实验室工具箱 | — | — | http://localhost:5176 (while the launcher is running) |

Additional notes:

- When JobRadar is started with `python backend/main.py`, the port comes from `config/network.yaml` (default 6175). Starting it directly with `uvicorn backend.main:app --reload` bypasses that entry point and uses uvicorn's default `127.0.0.1:8000`; pass `--host` / `--port` explicitly (for example, `--port 6175`) if needed.
- After building the Autumn Recruitment Tracker frontend, Flask serves `frontend/dist/` and the backend alone is enough at http://127.0.0.1:6174. In development mode, run both parts.
- The Literature Assistant backend defaults to **6173** (`BACKEND_PORT` in the code). The `5000` value in its subproject README is outdated; trust the code.
- The `8000` port in the JobRadar subproject README corresponds to uvicorn's default/older examples; `python backend/main.py` uses the 6175 value from `config/network.yaml`.

### 6.2 Batch Scripts

| Script | Purpose | Usability in this repository |
| --- | --- | --- |
| `一键启动工具箱.bat` | Finds the directory containing `tools.js`, starts the first `.exe` there with `--start` | Requires the launcher to be compiled first |
| `一键停止工具箱.bat` | Passes `--stop` to the same launcher | Requires the launcher to be compiled first |
| `000实验室工具箱/启动工具箱.bat` | Opens the launcher GUI; falls back to `index.html` if the `.exe` is missing | Opens the static page, but cannot start services |
| `000实验室工具箱/build_启动器.bat` | Rebuilds `工具箱启动器.exe` with `csc.exe` | Works on Windows |
| Per-tool `启动服务.bat` / `停止服务.bat` | Reads `端口配置.ini` and starts/stops frontend and backend | Parts that depend on `_runtime` need path changes |
| Per-tool `run_backend.bat` / `run_frontend.bat` | Calls `..\_runtime\python\python.exe` or `..\_runtime\node\...\npm.cmd` | **`_runtime` is not included, so these cannot run as-is**; use the manual commands or edit the scripts |
| `000秋招进程管理助手/start_backend.bat` | Creates `.venv` and installs `requirements.txt` if needed, then starts the backend | Uses the system Python and can run directly |
| `000秋招进程管理助手/start_frontend.bat` | Runs `npm install` on first use, then starts Vite | Can run directly |

> **Important**: the scripts under `000文献助手/启动/` use paths such as `%~dp0Front-end`, `%~dp0Back-end.py`, and `..\_runtime`, which do not match the current directory layout. The outer `000写作助手` scripts also reference a `frontend/` directory that does not exist at that level. These scripts come from the portable layout and must be adjusted before use in a source checkout.
>
> In addition, the static-page server command in `000实验室工具箱/端口配置.ini` also points to `..\_runtime\python\python.exe`. In a source checkout, change it to the system Python (for example, `python -m http.server {PORT} --bind 0.0.0.0`) or open `index.html` directly to browse the toolbox page.

## 7. Notes and Known Limitations

### 7.1 Content Not Tracked by the Repository

The following items are excluded by `.gitignore` and are not part of the Git repository; they may still exist in a local working copy.

- **Runtime**: the portable Python / Node.js `_runtime` is not tracked.
- **Dependency directories**: `.venv` and `node_modules` are not included.
- **Model weights**: `Qwen3-Embedding-0.6B`, `.safetensors`, and similar files are not included.
- **Data**: paper PDFs, `paper/`, `vector_db/`, `Obsidian笔记/`, SQLite databases, and JobRadar crawl data are not included.
- **Secrets and local state**: `.env`, cookies, logs, and caches are not included.
- **Build artifacts**: `.exe` and `dist/` are not included and must be built locally.

### 7.2 Keys and Privacy

- Each tool requires the user to obtain LLM / embedding service credentials and place them in `.env` or `llm_config.json`.
- The repository `.gitignore` excludes `**/.env`, `**/.env.*` (while keeping `.env.example`), cookie files, databases, and logs.
- Before committing, verify that real keys, personal application records, paper libraries, and experimental data are not staged.
- The school, majors, target companies, and cities in `000就业助手/config/profile.yaml` and `config/sources.yaml` are the original author's example configuration. Review and replace them as needed.

### 7.3 Known Functional and Integration Limitations (as of the current code)

1. **The Writing Assistant's AI and paper search are mocks**: `/ai/chat` returns a fixed simulated reply, and `/papers/search` returns a built-in mock paper list. Real model integration is not implemented.
2. **The Writing Assistant has a duplicated directory level**: the outer `000写作助手/backend/` lacks `services/` and cannot run standalone. The complete project is under `000写作助手/000写作助手/`.
3. **`tools.js` paths do not all match the filesystem**:
   - `000就业助手` has `run_backend.bat` / `run_frontend.bat` in the expected locations, and its paths match (the scripts still depend on the `_runtime` directory that is not included);
   - `000文献助手` keeps its scripts under `启动/`, while `tools.js` points to `run_backend.bat` / `run_frontend.bat` at the project root;
   - `000写作助手`'s `tools.js` entry expects `000写作助手/frontend`, but that directory only exists under the nested `000写作助手/000写作助手/frontend`.
   As a result, one-click startup is not guaranteed to bring up all three tools in this snapshot. Start them manually or correct the script paths first.
4. **Port conflict**: 000写作助手 and 000秋招进程管理助手 both default to frontend 5174 and backend 6174. Change one project's ports before running both. After changing 000写作助手's `BACKEND_PORT`, also update the `/paperapi` proxy target in `frontend/vite.config.ts` (or set `VITE_BACKEND_API`); otherwise the frontend still calls 6174.
5. **The Literature Assistant subproject README has an outdated port**: it says backend 5000, while the code defaults to 6173.
6. **JobRadar's Docker configuration is incomplete**: `docker-compose.yml` references a `Dockerfile` that is not included, so `docker compose up` cannot be used directly.
7. **Windows-only capabilities**: the C# launcher, `.bat` scripts, Windows Toast notifications, and `explorer.exe` integration work only on Windows.
8. **Cross-platform operation is unverified**: this project has not been fully validated on macOS / Linux. Running the backends and frontends manually should work in principle, but the scripts and desktop notifications are not guaranteed.
9. **No test suite covers every tool**: JobRadar includes pytest tests, and the Literature Assistant's `paper_dedup` includes some tests. The other tools do not provide a unified test suite. This README does not claim that all features have been tested.

### 7.4 LAN Access and Firewall

- The Vite frontends of the Literature, Writing, and Job assistants can be exposed to the LAN with `--host 0.0.0.0`; their backends bind to `127.0.0.1` by default and are reached through frontend proxies.
- The toolbox page is not a Vite application. It is served by the `python -m http.server ... --bind 0.0.0.0` command in `端口配置.ini`; in a source checkout, replace the `_runtime` path in that command with the system Python.
- The Autumn Recruitment Tracker's `npm run dev` script binds to `127.0.0.1` and does not broadcast to the LAN by default.
- If another device cannot connect, check that Windows Firewall allows inbound connections for `node.exe` / `python.exe`, and confirm both devices are on the same Wi-Fi.

## 8. Future Work

The repository has **no public roadmap**. The following gaps are visible in the code (a status record, not a commitment):

- connect the Writing Assistant's `/ai/chat` and `/papers/search` to real LLM and literature services instead of mocks;
- align `000实验室工具箱/tools.js` with the actual script locations;
- add a standalone `requirements.txt` for the Literature Assistant;
- add the missing `Dockerfile` so JobRadar's `docker-compose.yml` works;
- unify development ports to avoid the 000写作助手 / 000秋招进程管理助手 conflict.

## 9. Disclaimer and Open-Source Notes

- This project is intended for **personal learning, research, and productivity**. It comes with no warranty of availability, accuracy, or security.
- When using third-party services such as arXiv, GROBID, OpenAI-compatible LLM providers, the Qwen embedding model, or recruitment websites, comply with their terms of service, rate limits, and licenses.
- Paper PDFs, databases, notes, and crawled data may be subject to copyright or privacy restrictions. The repository intentionally excludes them; do not commit data that should not be public.
- The repository currently **does not include a `LICENSE` file**. Until the author adds one, all rights are reserved by default. Contact the repository author before reuse, redistribution, or commercial use.
- If you find keys, personal information, or restricted material accidentally included in the repository, please report it through a GitHub Issue or the author's contact so it can be removed.
