# -*- coding: utf-8 -*-
"""增量功能路由：模板 JSON 解析、Word 导出、系统打开文件。

通过 register(app, project_root_fn) 挂载到 main.py 的 FastAPI 实例，
避免与主文件产生循环导入。
"""
from __future__ import annotations

import json as _json
import os as _os
import shutil as _shutil
import subprocess as _subprocess
import threading as _threading
from pathlib import Path as _Path

from fastapi import HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel as _BaseModel

from services.template_config import (
    find_template_files as _find_template_files,
    load_template as _load_template,
)
from services import word_export as _word_export


class ExportWordStartRequest(_BaseModel):
    project_path: str
    filename: str
    output_path: str
    template_filename: str | None = None


class ProjectCreateRequest(_BaseModel):
    project_path: str
    filename: str
    is_dir: bool = False


class ProjectRenameRequest(_BaseModel):
    project_path: str
    old_path: str
    new_path: str


class ProjectDeleteRequest(_BaseModel):
    project_path: str
    filename: str


class EditorSettingsRequest(_BaseModel):
    settings: dict


def register(app, project_root_fn) -> None:
    def _resolve_in_project(project_path: str, rel: str) -> _Path:
        """工程内相对路径 -> 绝对路径（防穿越）。"""
        root = _Path(project_path).resolve()
        target = (root / rel).resolve()
        if target != root and root not in target.parents:
            raise HTTPException(status_code=400, detail="非法路径")
        return target

    @app.post("/project/create")
    def project_create(req: ProjectCreateRequest):
        """新建文件/文件夹（已存在时报错）。"""
        target = _resolve_in_project(req.project_path, req.filename)
        if target.exists():
            raise HTTPException(status_code=400, detail=f"已存在：{req.filename}")
        if req.is_dir:
            target.mkdir(parents=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
        return {"status": "ok", "path": req.filename}

    @app.post("/project/rename")
    def project_rename(req: ProjectRenameRequest):
        """重命名/移动（new_path 可含子路径实现移动）。"""
        src = _resolve_in_project(req.project_path, req.old_path)
        dst = _resolve_in_project(req.project_path, req.new_path)
        if not src.exists():
            raise HTTPException(status_code=404, detail=f"原路径不存在：{req.old_path}")
        if dst.exists():
            raise HTTPException(status_code=400, detail=f"目标已存在：{req.new_path}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        _shutil.move(str(src), str(dst))
        return {"status": "ok", "old_path": req.old_path, "new_path": req.new_path}

    @app.post("/project/delete")
    def project_delete(req: ProjectDeleteRequest):
        """删除文件或文件夹（文件夹递归删除，前端已二次确认）。"""
        target = _resolve_in_project(req.project_path, req.filename)
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"路径不存在：{req.filename}")
        if target.is_dir():
            _shutil.rmtree(str(target))
        else:
            target.unlink()
        return {"status": "ok"}

    @app.get("/editor-settings")
    def editor_settings_get():
        cfg = _Path(__file__).resolve().parent.parent / "editor-settings.json"
        if not cfg.exists():
            return {"settings": None}
        try:
            return {"settings": _json.loads(cfg.read_text(encoding="utf-8-sig"))}
        except Exception:
            raise HTTPException(status_code=500, detail="editor-settings.json 解析失败，请检查该文件格式")

    @app.post("/editor-settings")
    def editor_settings_post(req: EditorSettingsRequest):
        cfg = _Path(__file__).resolve().parent.parent / "editor-settings.json"
        cfg.write_text(_json.dumps(req.settings, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"status": "ok"}

    @app.get("/project/raw")
    def project_raw(path: str, filename: str):
        """返回工程内原始文件（图片等二进制资源），供预览器渲染相对路径图片。"""
        root = project_root_fn(path)
        target = _Path(root) / filename
        # 防路径穿越：目标必须仍在工程目录内
        resolved = target.resolve()
        if resolved != _Path(root).resolve() and _Path(root).resolve() not in resolved.parents:
            raise HTTPException(status_code=400, detail="非法路径")
        if not resolved.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")
        return FileResponse(resolved)

    @app.get("/project/template-candidates")
    def project_template_candidates(path: str):
        """列出工程内候选模板 JSON 文件。"""
        root = project_root_fn(path)
        return {"files": _find_template_files(root)}

    @app.get("/project/template-config")
    def project_template_config(path: str, filename: str | None = None):
        """解析模板要求 JSON，返回格式配置或带错误位置的友好提示。"""
        root = project_root_fn(path)
        return _load_template(root, filename)

    @app.post("/export/word/start")
    def export_word_start(req: ExportWordStartRequest):
        """启动 Word 导出后台任务（带进度）。"""
        project_root_fn(req.project_path)
        template = _load_template(_Path(req.project_path).resolve(), req.template_filename)
        config = template.get("config") if template.get("status") == "ok" else None
        job_id = _word_export.start_export_job(
            req.project_path, req.filename, req.output_path, config
        )
        return {"job_id": job_id}

    @app.get("/export/word/progress/{job_id}")
    def export_word_progress(job_id: str):
        _word_export.cleanup_jobs()
        job = _word_export.get_export_status(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="导出任务不存在或已过期")
        return {
            "status": job.status,
            "progress": job.progress,
            "step": job.step,
            "output_path": job.output_path,
            "error": job.error,
        }

    @app.get("/system/open")
    def system_open(path: str, reveal: bool = False):
        """用系统默认程序打开文件，或用资源管理器定位文件/打开文件夹。"""
        target = _Path(path)
        if not target.exists():
            raise HTTPException(status_code=400, detail="路径不存在")
        try:
            if reveal:
                _subprocess.Popen(["explorer", "/select,", str(target)])
            else:
                _os.startfile(str(target))  # type: ignore[attr-defined]
        except OSError:
            raise HTTPException(status_code=500, detail="系统打开失败，请手动打开该路径")
        return {"status": "ok"}
