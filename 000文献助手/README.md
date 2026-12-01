# arXiv Paper Library

一个全栈的学术论文本地管理与检索系统：从 arXiv 爬取论文、GROBID 解析全文、LLM 深度分析、构建引用网络、建立 RAG 知识库问答，最终以 Web 应用（Flask 后端 + Vue 3 前端）形式浏览、检索、订阅论文。

## 项目架构

```
000全栈开发学习/
├── main.py                      # 论文爬取主程序（arXiv API + GROBID + LLM 分析 + 引用构建）
├── main_today.py                # "只爬今天"的增量版本（与 main.py 互不影响）
├── Back-end.py                  # Flask 后端（REST API + Jinja2 模板 + RAG 聊天 + RSS）
├── grobid_process.py            # GROBID PDF 解析（PDF -> TEI XML -> Markdown）
├── LLM_API.py                   # LLM 论文深度分析（DeepSeek API）
├── get_final_label.py           # LLM 最终科研标签打标（结合规则初筛 + 深度分析）
├── rule_filter.py               # 规则关键词初筛（不调 LLM）
├── radar_chart.py               # 论文雷达图生成
├── raw_fix.py                   # 修复被截断的 analysis.json
├── check_topic_papers.py        # 论文主题符合性检查
├── build_obsidian_notes.py      # Obsidian 笔记生成器
├── backfill_paper_updated.py    # 从 arXiv API 回填论文更新时间（updated）
├── server_config.py             # 宿主机大模型服务配置（预留接口）
├── run_rag.py                   # RAG 科研问答命令行入口
├── get_embedding.py             # 论文向量生成（Qwen3-Embedding-0.6B）
├── rag/                         # RAG 检索问答包
│   ├── chat_api.py              #   Flask Blueprint（/api/chat/rag 问答接口）
│   ├── rag_pipeline.py          #   问答流水线（检索 + 拼装上下文 + LLM 回答）
│   ├── retriever.py             #   FAISS 向量检索
│   ├── embedding.py             #   Embedding 模型封装
│   ├── llm.py                   #   LLM 客户端（API 优先 / 本地模型兜底）
│   └── context_builder.py       #   上下文拼装
├── backend/                     # 后端扩展模块
│   ├── routes/rss.py            #   RSS 路由（/rss/feed、/api/rss/info）
│   ├── services/rss_service.py  #   RSS 数据服务（当天更新筛选 + 推荐）
│   └── utils/
│       ├── rss_generator.py     #   RSS 2.0 XML 生成
│       └── rss_html_view.py     #   RSS 浏览器 HTML 阅读页渲染
├── my_function/                 # 爬虫辅助模块
│   ├── utlis.py                 #   数据库操作（建表/写入/更新/查询 updated）
│   ├── check_db.py              #   文件夹 ↔ 数据库双向同步（含 updated）
│   ├── build_cite_db.py         #   引用网络构建（OpenAlex）
│   └── ieee_downloader.py       #   IEEE Xplore 论文下载器（REST API）
├── paper_dedup/                 # 论文实体归一化与去重
│   ├── run_db_dedup.py          #   主库接入脚本
│   ├── repository.py            #   去重库存储（papers_dedup.db）
│   ├── identifier.py            #   论文标识生成（PAPER-xxxxxx）
│   ├── title_matcher.py         #   标题相似度匹配
│   ├── author_matcher.py        #   作者归一化
│   ├── embedding_matcher.py     #   向量相似度匹配
│   └── llm_verifier.py          #   LLM 合并验证
├── Front-end/                   # Vue 3 前端（SPA）
│   └── src/
│       ├── views/               #   页面（Home/Papers/Detail/Authors/AuthorDetail）
│       ├── components/
│       │   ├── RssSubscribe/    #   RSS 订阅按钮与弹窗
│       │   └── AIChatAssistant/ #   全局悬浮 AI 文献助手
│       ├── router/index.ts      #   路由
│       └── stores/              #   Pinia 状态
├── paper/                       # 论文本地存储
│   └── <领域>/
│       └── <论文标题>/
│           ├── info.md          # 基本信息（含 Published / Updated 时间）
│           ├── paper.pdf        # PDF 原文
│           ├── paper.xml        # GROBID TEI XML
│           ├── paper.md         # Markdown 正文
│           ├── analysis.json    # LLM 结构化分析
│           ├── final_label.json # LLM 最终标签
│           ├── cite_ref.db      # 引用关系数据库
│           └── citation_graph.json
├── db/papers.db                 # SQLite 主库（含 updated 列、FTS5 全文索引）
├── vector_db/                   # FAISS 向量库（faiss.index + metadata.json）
├── Qwen3-Embedding-0.6B/        # 本地 Embedding 模型
├── templates/ static/           # Flask 传统模板渲染（保留）
└── Obsidian笔记/                # 生成的 Obsidian 笔记
```

## 各模块说明

### 1. main.py — 论文爬取与处理

从 arXiv API 检索论文，完成流水线：

1. **检索** — arXiv API 按关键词搜索（多研究组 × 多 Query）
2. **更新时间检查** — 解析每篇论文的 `updated`（arXiv 最近更新时间，缺失时回退 `published`），与数据库记录比较：
   - 已存在且无更新 → 跳过（避免重复下载/重复分析）
   - 已存在但有新版 → 重新下载 PDF、重写 info.md、原地 UPDATE 数据库（保持 id 不变）
   - 不存在 → 新增入库
3. **下载 PDF** — 带重试与退避
4. **信息落盘** — info.md 写入标题/作者/Published/**Updated**/URL/PDF/摘要；元数据写入 `db/papers.db`
5. **限流控制** — 请求间隔 6s（API）/ 8s（组间）

`main_today.py` 为增量版本：`ONLY_TODAY = True` 时每个关键词只爬今天发布的论文。

运行前需启动 GROBID Docker 容器：

```bash
docker run -d -p 8070:8070 lfoppiano/grobid:0.8.1
python main.py
```

### 2. 论文分析流水线

爬取完成后按序执行以下脚本：

| 脚本 | 作用 |
| ---- | ---- |
| `grobid_process.py` | 遍历论文 PDF，调 GROBID 转为 TEI XML + Markdown |
| `rule_filter.py` | 关键词规则初筛，生成 `rule_filter.json`（不调 LLM） |
| `LLM_API.py` | 调 DeepSeek API 做深度结构化分析，生成 `analysis.json` |
| `get_final_label.py` | 综合规则初筛 + 深度分析，LLM 打最终科研标签 |
| `radar_chart.py` | 依据评分生成雷达图 |
| `check_topic_papers.py` | 检查论文是否属于所在主题文件夹，不符则删除 |
| `build_obsidian_notes.py` | 为每篇论文生成 Obsidian 笔记 |
| `backfill_paper_updated.py` | 从 arXiv API 回填全部论文的更新时间（一次性，也可按需重跑） |

### 3. my_function/ — 数据库与辅助

- `utlis.py` — 数据库基础操作：`init_database()`（建表含 `updated` 列、兼容旧库补列）、`save_to_database()`、`update_paper()`（原地更新保持 id 不变）、`get_paper_updated()`、`get_all_papers()`、`delete_paper()`
- `check_db.py` — **文件夹 ↔ 数据库双向同步**：以 arxiv_id 为键，新增/删除/更新。更新检测覆盖 title / keyword / **updated**（仅当 info.md 存在 `**Updated:**` 字段时同步，旧数据缺失时保持数据库原值）
- `build_cite_db.py` — 基于 OpenAlex API 构建引用网络（References / Citations），每篇论文生成 `cite_ref.db` 与 `citation_graph.json`
- `ieee_downloader.py` — IEEE Xplore REST API 论文下载器

### 4. RAG 文献知识库

- `get_embedding.py` — 读取 `analysis.json` + `final_label.json` 拼接文本，用 Qwen3-Embedding-0.6B 生成 1024 维向量（`last_token_pool` + L2 归一化），存入 `vector_db/`（FAISS IndexFlatIP）
- `run_rag.py` — 命令行问答入口（API 优先 / 本地模型兜底）
- `rag/chat_api.py` — Flask Blueprint（`/api/chat/rag` 问答 + `/api/chat/rag/health` 健康检查），全局单例 pipeline，后台线程预热，不阻塞服务启动
- `server_config.py` — 宿主机大模型服务预留接口（LLM 8000 / Embedding 8001），优先级：显式参数 > 环境变量 > 服务器 > 默认
- LLM 默认 DeepSeek API key 内置于 `rag/llm.py`，可用环境变量 `LLM_API_KEY` / `LLM_API_BASE` / `LLM_MODEL` 覆盖

### 5. paper_dedup/ — 论文去重

把主库论文全量跑实体归一化/去重：每条记录 resolve 到去重库（跨批次累积实体），同一论文的不同来源/版本归并到同一 PAPER 实体。匹配手段：标题相似度、作者归一化、向量相似度、LLM 合并验证。结果回写主库 `dedup_paper_id` 列。

### 6. Back-end.py — Flask 后端

双模式服务：Jinja2 模板渲染（保留）+ REST API（Vue 前端使用）。

| 功能 | API 路由 |
| ---- | -------- |
| 首页/统计 | `/api/home` |
| 论文列表/搜索 | `/api/papers`（FTS5 布尔搜索、年份/作者/分类筛选、分页排序） |
| 论文详情 | `/api/papers/<id>` |
| 论文 LLM 分析 | `/api/papers/<id>/analysis`（`?raw=1` 下载原始 JSON） |
| 引用数据 | `/api/papers/<id>/citations` |
| 作者列表/详情 | `/api/authors`、`/api/author/<name>` |
| PDF 下载 | `/api/papers/<id>/pdf` |
| 手动同步 | `/api/sync` |
| AI 文献助手 | `/api/chat/rag`（RAG 问答） |
| RSS 信息 | `/api/rss/info` |

### 7. RSS 订阅

- **推送语义**：每天推送**当天在 arXiv 上更新过的论文**（按 `updated` 字段筛选，非本地入库时间）
- `/rss/feed` 双端响应：
  - **浏览器**访问 → 渲染好的 HTML 阅读页（顶部订阅地址可复制、**左侧 Categories 分类筛选**、条目跳转站内论文详情页 `/paper/<id>`）
  - **RSS 阅读器**订阅 → 标准 RSS 2.0 XML（条目 link 同样指向站内页）
  - 今天无更新论文时，自动按领域随机推荐文献（每个领域 3 篇，刷新换一批）；`?format=xml` 强制返回 XML
- 前端头部 📡 按钮弹出订阅弹窗，支持复制/打开 RSS 地址

### 8. Front-end — Vue 3 SPA

技术栈：**Vue 3 + TypeScript + Vite + Vue Router + Pinia**

页面路由：

- `/` — 首页（论文统计、最新论文）
- `/papers` — 论文浏览（搜索、筛选、分页、分类侧栏）
- `/paper/:id` — 论文详情（元数据含 **Last Updated**、AI Analysis、引用树、PDF 预览）
- `/authors`、`/author/:name` — 作者列表与详情

全局组件：

- **RssSubscribe**（📡）— 头部 RSS 订阅按钮与弹窗
- **AIChatAssistant** — 右下角悬浮 AI 文献助手（Markdown 安全渲染，无 UI 库依赖，全部样式走 CSS 变量）

交互特性：深色/浅色主题切换、主题色自定义（6 套 accent）、桌面宠物动画、页面浏览量统计。

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 22+
- Docker（运行 GROBID）
- 论文向量化需要本机可加载 Qwen3-Embedding-0.6B（RAG 功能按需）

### 1. 启动后端

```bash
pip install flask
python Back-end.py
```

后端默认运行在 `http://localhost:5000`（启动时自动同步论文文件夹、预热 RAG）。

### 2. 启动前端

```bash
cd Front-end
npm install
npm run dev
```

前端开发服务器默认 `http://localhost:5173`，API 请求自动代理到后端 5000。

### 3. 爬取论文（完整流程）

```bash
docker run -d -p 8070:8070 lfoppiano/grobid:0.8.1   # GROBID
python main.py                                       # 爬取 + 解析 + 入库
python grobid_process.py                             # PDF -> XML/MD
python rule_filter.py && python LLM_API.py           # 规则初筛 + LLM 深度分析
python get_final_label.py                            # 最终打标
python backfill_paper_updated.py                     # 回填 arXiv 更新时间
python my_function/check_db.py                       # 文件夹 ↔ 数据库同步
python my_function/build_cite_db.py                  # 引用网络（可选）
python get_embedding.py                              # 向量化（RAG 需要）
```

### 4. RAG 命令行问答

```bash
python run_rag.py --question "你的问题"
```

## API 接口示例

```bash
# 首页数据
curl http://localhost:5000/api/home

# 搜索论文（FTS5 布尔搜索）
curl "http://localhost:5000/api/papers?q=KV%20cache&sort=newest&page=1&per_page=20"

# 论文详情 / LLM 分析 / 引用关系
curl http://localhost:5000/api/papers/1
curl http://localhost:5000/api/papers/1/analysis
curl http://localhost:5000/api/papers/1/citations

# AI 文献助手问答
curl -X POST http://localhost:5000/api/chat/rag -H "Content-Type: application/json" \
     -d '{"question": "什么是 KV cache offloading？"}'

# RSS 订阅（浏览器访问得到 HTML 阅读页，阅读器得到 XML）
curl http://localhost:5000/rss/feed
curl http://localhost:5000/api/rss/info
```

## 注意事项

- **更新时间字段**：`papers.updated` 记录论文在 arXiv 上的最后更新时间（YYYY-MM-DD），由 `main.py` 爬取时写入、`backfill_paper_updated.py` 回填、`check_db.py` 同步维护；RSS 推送和详情页 "Last Updated" 均依赖该字段
- **数据库兼容**：`init_database()` / `check_db.py` 会自动为旧库补充缺失列（updated / status / keyword / created_time）
- **本地 Embedding**：项目未安装 sentence-transformers，统一用 transformers 原生加载 Qwen3-Embedding-0.6B；FAISS 索引在 Windows 中文路径下需用 Python 字节流反序列化
