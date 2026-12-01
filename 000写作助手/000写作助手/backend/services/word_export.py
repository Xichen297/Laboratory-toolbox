# -*- coding: utf-8 -*-
"""Markdown + 模板 JSON -> Word (.docx) 导出。

转换链路：
  1. pandoc 把 Markdown（含 $...$/$$...$$ 数学、表格、图片、加粗斜体）
     转成 docx —— LaTeX 公式由 pandoc 原生转成 Word OMML 数学公式，不是截图；
  2. python-docx 按模板 JSON 的样式配置做后处理：页边距、正文/标题字体字号、
     行距、段前段后、首行缩进等（全部来自模板 JSON，不硬编码）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ProgressCB = Callable[[int, str], None]

_ALIGN_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _find_pandoc() -> str:
    """优先用 pypandoc 自带的 pandoc，其次 PATH。

    注意：pypandoc 内部记录的安装路径在中文目录下可能有编码问题，
    因此这里基于 pypandoc 包的真实位置（__file__）定位 pandoc.exe。
    """
    try:
        import pypandoc  # type: ignore

        pkg_dir = Path(pypandoc.__file__).resolve().parent / "files"
        for name in ("pandoc.exe", "pandoc"):
            candidate = pkg_dir / name
            if candidate.exists():
                return str(candidate)
        path = pypandoc.get_pandoc_path()
        if path and Path(path).exists():
            return str(path)
    except Exception:
        pass
    which = shutil.which("pandoc")
    if which:
        return which
    raise FileNotFoundError("pandoc")


# ---------------------------------------------------------------- 样式后处理


def _ensure_spacing_el(pPr) -> Any:
    el = pPr.find(qn("w:spacing"))
    if el is None:
        el = OxmlElement("w:spacing")
        pPr.append(el)
    return el


def _ensure_ind_el(pPr) -> Any:
    el = pPr.find(qn("w:ind"))
    if el is None:
        el = OxmlElement("w:ind")
        pPr.append(el)
    return el


def apply_font(style, spec: dict[str, Any]) -> None:
    font = style.font
    if spec.get("font_western"):
        font.name = spec["font_western"]
    if spec.get("size_pt"):
        font.size = Pt(float(spec["size_pt"]))
    if "bold" in spec and spec["bold"] is not None:
        font.bold = bool(spec["bold"])
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    if spec.get("font_cn"):
        rfonts.set(qn("w:eastAsia"), str(spec["font_cn"]))


def apply_paragraph(style, spec: dict[str, Any]) -> None:
    pf = style.paragraph_format
    if spec.get("line_spacing"):
        pf.line_spacing = float(spec["line_spacing"])
    if spec.get("align") and spec["align"] in _ALIGN_MAP:
        pf.alignment = _ALIGN_MAP[spec["align"]]
    pPr = style.element.get_or_add_pPr()
    spacing_el = _ensure_spacing_el(pPr)
    if spec.get("space_before_lines") is not None:
        spacing_el.set(qn("w:beforeLines"), str(int(round(float(spec["space_before_lines"]) * 100))))
    if spec.get("space_after_lines") is not None:
        spacing_el.set(qn("w:afterLines"), str(int(round(float(spec["space_after_lines"]) * 100))))
    if spec.get("first_line_indent_chars"):
        ind = _ensure_ind_el(pPr)
        ind.set(qn("w:firstLineChars"), str(int(round(float(spec["first_line_indent_chars"]) * 100))))


def apply_template_styles(doc, config: dict[str, Any]) -> None:
    """按模板配置把样式写入 pandoc 生成的 docx。"""
    styles_cfg = (config or {}).get("styles") or {}
    style_map = {
        "Normal": "normal",
        "Body Text": "normal",
        "First Paragraph": "normal",
        "Heading 1": "heading1",
        "Heading 2": "heading2",
        "Heading 3": "heading3",
    }
    for style_name, cfg_key in style_map.items():
        spec = styles_cfg.get(cfg_key)
        if not spec:
            continue
        try:
            style = doc.styles[style_name]
        except KeyError:
            continue
        apply_font(style, spec)
        apply_paragraph(style, spec)

    # 图注/表注：沿用正文字体但字号小一级（若有五号参考则用之），居中
    caption_spec = dict(styles_cfg.get("normal") or {})
    if caption_spec.get("size_pt"):
        caption_spec["size_pt"] = caption_spec["size_pt"] - 1.5
    caption_spec["align"] = "center"
    caption_spec["first_line_indent_chars"] = None
    for style_name in ("Image Caption", "Table Caption", "Caption"):
        try:
            style = doc.styles[style_name]
        except KeyError:
            continue
        apply_font(style, caption_spec)
        apply_paragraph(style, caption_spec)

    # 页边距（来自模板 JSON）
    margins = ((config or {}).get("page") or {}).get("margins_cm") or {}
    for section in doc.sections:
        if margins.get("top"):
            section.top_margin = Cm(float(margins["top"]))
        if margins.get("bottom"):
            section.bottom_margin = Cm(float(margins["bottom"]))
        if margins.get("left"):
            section.left_margin = Cm(float(margins["left"]))
        if margins.get("right"):
            section.right_margin = Cm(float(margins["right"]))


# ---------------------------------------------------------------- 导出主流程


def export_word(
    project_path: str,
    filename: str,
    output_path: str,
    template_config: dict[str, Any] | None,
    progress: ProgressCB | None = None,
) -> Path:
    def report(pct: int, step: str) -> None:
        if progress:
            progress(pct, step)

    root = Path(project_path).resolve()
    md_file = (root / filename).resolve()
    if not md_file.is_file():
        raise FileNotFoundError(f"Markdown 文件不存在：{filename}")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    pandoc = _find_pandoc()
    report(10, "正在读取 Markdown…")
    md_text = md_file.read_text(encoding="utf-8", errors="replace")

    tmp_dir = Path(tempfile.mkdtemp(prefix="word_export_"))
    tmp_md = tmp_dir / "input.md"
    tmp_docx = tmp_dir / "converted.docx"
    tmp_md.write_text(md_text, encoding="utf-8")

    try:
        report(25, "正在转换 Markdown（标题/表格/图片/公式）…")
        cmd = [
            pandoc,
            str(tmp_md),
            "-f",
            "markdown+tex_math_dollars+tex_math_single_backslash+pipe_tables",
            "-t",
            "docx",
            "-o",
            str(tmp_docx),
            "--resource-path",
            os.pathsep.join({str(root), str(md_file.parent)}),
            "--standalone",
        ]
        result = subprocess.run(
            cmd, cwd=str(root), capture_output=True, text=True, timeout=600,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if result.returncode != 0:
            stderr_tail = (result.stderr or "").strip().splitlines()
            detail = stderr_tail[-1] if stderr_tail else "未知错误"
            raise RuntimeError(f"文档转换失败：{detail}")

        report(70, "正在按模板要求排版…")
        doc = Document(str(tmp_docx))
        if template_config:
            apply_template_styles(doc, template_config)
        report(90, "正在写入输出文件…")
        try:
            doc.save(str(output))
        except PermissionError:
            raise RuntimeError("输出文件被占用（可能正被 Word 打开），请关闭后重试")
        report(100, "导出完成")
        return output
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------- 后台任务


class ExportJob:
    def __init__(self) -> None:
        self.status = "running"
        self.progress = 0
        self.step = "准备导出…"
        self.output_path: str | None = None
        self.error: str | None = None


_JOBS: dict[str, ExportJob] = {}


def start_export_job(
    project_path: str,
    filename: str,
    output_path: str,
    template_config: dict[str, Any] | None,
) -> str:
    job_id = uuid.uuid4().hex[:12]
    job = ExportJob()
    _JOBS[job_id] = job

    def run() -> None:
        try:
            out = export_word(
                project_path, filename, output_path, template_config,
                progress=lambda p, s: (setattr(job, "progress", p), setattr(job, "step", s)),
            )
            job.output_path = str(out)
            job.status = "done"
        except FileNotFoundError as e:
            job.status = "error"
            name = getattr(e, "filename", None) or str(e)
            if "pandoc" in name:
                job.error = "导出组件（pandoc）缺失，请重新安装运行环境后重试。"
            else:
                job.error = str(e)
        except subprocess.TimeoutExpired:
            job.status = "error"
            job.error = "导出超时，文档可能过大，请稍后重试。"
        except RuntimeError as e:
            job.status = "error"
            job.error = str(e)
        except Exception:
            job.status = "error"
            job.error = "导出失败：无法处理该文档，请检查 Markdown 内容与模板 JSON 后重试。"

    threading.Thread(target=run, daemon=True).start()
    return job_id


def get_export_status(job_id: str) -> ExportJob | None:
    job = _JOBS.get(job_id)
    if job and job.status in ("done", "error"):
        # 保留一段时间供查询，避免内存累积
        expire = getattr(job, "_expire", None)
        if expire is None:
            job._expire = time.time() + 600  # type: ignore[attr-defined]
    return job


def cleanup_jobs() -> None:
    now = time.time()
    for jid in list(_JOBS):
        job = _JOBS[jid]
        expire = getattr(job, "_expire", None)
        if expire and now > expire:
            _JOBS.pop(jid, None)
