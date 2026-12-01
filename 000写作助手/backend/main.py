import os
import tempfile
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

app = FastAPI(title="AI Paper Workspace API")

# 允许前端 Vite dev server 跨域调用（Demo 阶段放开所有来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PAPERS = [
    {"title": "Cell-Free Massive MIMO", "author": "Ngo", "year": 2017},
    {"title": "Massive MIMO for Next Generation Wireless Systems", "author": "Marzetta", "year": 2010},
    {"title": "Deep Reinforcement Learning for UAV Networks", "author": "Wang", "year": 2024},
    {"title": "A Survey on Semantic Communications", "author": "Liu", "year": 2023},
    {"title": "Attention Is All You Need", "author": "Vaswani", "year": 2017},
    {"title": "Federated Learning: Opportunities and Challenges", "author": "McMahan", "year": 2019},
    {"title": "Energy-Efficient Wireless Edge Computing", "author": "Zhang", "year": 2022},
    {"title": "Reconfigurable Intelligent Surfaces: Principles and Applications", "author": "Wu", "year": 2021},
]


class ChatRequest(BaseModel):
    message: str


class DocumentSaveRequest(BaseModel):
    title: str
    content: str


@app.get("/papers/search")
def search_papers(q: str = ""):
    """按标题或作者模糊搜索文献，q 为空时返回全部（mock 数据）。"""
    keyword = q.strip().lower()
    if not keyword:
        return {"papers": PAPERS}
    results = [
        p
        for p in PAPERS
        if keyword in p["title"].lower() or keyword in p["author"].lower()
    ]
    return {"papers": results}


@app.post("/ai/chat")
def ai_chat(req: ChatRequest):
    """模拟 AI 回复，接入真实模型后替换此处逻辑。"""
    return {
        "reply": f"（后端模拟回复）收到你的问题：{req.message}。接入真实模型后，我可以帮你总结论文、润色段落或生成内容。"
    }


@app.post("/document/save")
def save_document(req: DocumentSaveRequest):
    """模拟保存文档，后续接入数据库/文件存储。"""
    return {"status": "ok", "title": req.title, "chars": len(req.content), "message": "文档已保存（mock）"}


class ProjectOpenRequest(BaseModel):
    path: str


class ProjectSaveRequest(BaseModel):
    path: str
    filename: str
    content: str


class ProjectInitTemplateRequest(BaseModel):
    path: str
    filename: str
    content: str


def _project_root(path: str) -> Path:
    root = Path(path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=400, detail="目录不存在")
    return root


def _safe_target(root: Path, filename: str) -> Path:
    target = (root / filename).resolve()
    if target != root and root not in target.parents:
        raise HTTPException(status_code=400, detail="非法路径")
    return target


@app.post("/project/open")
def project_open(req: ProjectOpenRequest):
    """打开本地工程目录：列出文件树，并读取默认主文件（paper.md / main.tex）。"""
    root = _project_root(req.path)
    files = []
    for p in sorted(root.rglob("*")):
        if p.name.startswith("."):
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        files.append({"path": rel, "is_dir": p.is_dir(), "size": p.stat().st_size if p.is_file() else 0})
    default_file = None
    content = ""
    for name in ("paper.md", "main.md", "main.tex"):
        f = root / name
        if f.is_file():
            default_file = name
            content = f.read_text(encoding="utf-8", errors="replace")
            break
    return {"name": root.name, "path": str(root), "files": files, "default_file": default_file, "content": content}


@app.get("/project/read")
def project_read(path: str, filename: str):
    """读取工程内单个文本文件。"""
    root = _project_root(path)
    target = _safe_target(root, filename)
    if not target.is_file():
        raise HTTPException(status_code=400, detail="文件不存在")
    return {"filename": filename, "content": target.read_text(encoding="utf-8", errors="replace")}


@app.get("/project/list-dir")
def project_list_dir(path: str = ""):
    """目录浏览（选择工程用）：返回当前目录的子目录列表；path 为空时返回盘符列表。"""
    if not path.strip():
        # Windows 盘符浏览入口
        import string

        drives = [
            {"path": f"{d}:\\", "name": f"{d}:\\"}
            for d in string.ascii_uppercase
            if Path(f"{d}:\\").exists()
        ]
        return {"path": "", "parent": None, "dirs": drives}

    root = _project_root(path)
    # 盘符根目录的 parent 用空串表示"回到盘符列表"，区别于"无上级"的 None
    parent = str(root.parent) if root.parent != root else ""
    dirs = []
    try:
        entries = sorted(os.listdir(root), key=str.lower)
    except OSError:
        raise HTTPException(status_code=400, detail="无法读取目录")
    for name in entries:
        if name.startswith("."):
            continue
        p = root / name
        if p.is_dir():
            dirs.append({"path": str(p), "name": name})
    return {"path": str(root), "parent": parent, "dirs": dirs}


@app.post("/project/save")
def project_save(req: ProjectSaveRequest):
    """把内容写入工程目录下的文件。"""
    root = _project_root(req.path)
    target = _safe_target(root, req.filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(req.content, encoding="utf-8")
    return {"status": "ok", "filename": req.filename, "message": "Project saved successfully"}


@app.post("/project/init-template")
def project_init_template(req: ProjectInitTemplateRequest):
    """在工程目录生成模板骨架：主文件 + reference.bib + sections/ + figure/。"""
    root = _project_root(req.path)
    (root / "sections").mkdir(exist_ok=True)
    (root / "figure").mkdir(exist_ok=True)
    target = _safe_target(root, req.filename)
    target.write_text(req.content, encoding="utf-8")
    if not (root / "reference.bib").exists():
        (root / "reference.bib").write_text(
            "@misc{key2024,\n  title = {Your Reference},\n  author = {Author, A.},\n  year = {2024}\n}\n",
            encoding="utf-8",
        )
    return {"status": "ok", "message": "模板已生成", "default_file": req.filename}


@app.get("/project/export-zip")
def project_export_zip(path: str):
    """把整个工程目录打包为 ZIP 下载。"""
    root = _project_root(path)
    fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    tmp_path = Path(tmp_name)
    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in root.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(root))
    return FileResponse(
        tmp_path,
        filename=f"{root.name}.zip",
        media_type="application/zip",
        background=BackgroundTask(lambda: tmp_path.unlink(missing_ok=True)),
    )


# ---- 增量功能路由：模板 JSON / Word 导出 / 系统打开 ----
from services.main_routes import register as _register_increment_routes  # noqa: E402

_register_increment_routes(app, _project_root)

def _load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip()
    return env


def _config_int(env: dict[str, str], key: str, default: int) -> int:
    try:
        return int(env.get(key, default))
    except ValueError:
        return default


if __name__ == "__main__":
    import uvicorn

    # 端口优先级：环境变量 BACKEND_PORT（启动脚本可覆盖）> 工程根目录 .env 的 BACKEND_PORT
    root_env = _load_env(Path(__file__).resolve().parent.parent / ".env")
    port = int(os.environ.get("BACKEND_PORT") or _config_int(root_env, "BACKEND_PORT", 6174))
    uvicorn.run(app, host="127.0.0.1", port=port)
