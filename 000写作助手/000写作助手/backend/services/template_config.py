# -*- coding: utf-8 -*-
"""模板要求 JSON 解析与论文格式配置构建。

模板 JSON 是论文格式规范的唯一来源：字体、字号、行距、标题格式等
全部动态读取，不在此模块中硬编码任何具体格式要求。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

TEMPLATE_NAME_EXACT = "模板要求.json"
TEMPLATE_NAME_PATTERNS = [
    re.compile(r"模板.*\.json$", re.IGNORECASE),
    re.compile(r".*格式.*\.json$", re.IGNORECASE),
]


def find_template_files(root: Path) -> list[str]:
    """在工程内查找候选模板 JSON（精确名优先，其次按文件名模式匹配）。"""
    found: list[str] = []
    for p in root.rglob("*.json"):
        if p.name.startswith("."):
            continue
        rel = p.relative_to(root).as_posix()
        if p.name == TEMPLATE_NAME_EXACT or any(rx.search(p.name) for rx in TEMPLATE_NAME_PATTERNS):
            found.append(rel)
    found.sort(key=lambda s: (s != TEMPLATE_NAME_EXACT, len(s), s))
    return found


def _err(message: str, file: str | None = None, errors: list[str] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"status": "error", "message": message}
    if file:
        out["file"] = file
    if errors:
        out["errors"] = errors
    return out


def _font_of(spec: dict[str, Any] | None) -> dict[str, Any]:
    return (spec or {}).get("font") or {}


def _build_style(spec: dict[str, Any] | None) -> dict[str, Any]:
    spec = spec or {}
    font = _font_of(spec)
    spacing = (spec.get("spacing") or {}).get("line_spacing") or {}
    out: dict[str, Any] = {
        "font_cn": font.get("chinese"),
        "font_western": font.get("western"),
        "size_pt": font.get("size_pt"),
        "size_name": font.get("size_name"),
        "bold": spec.get("bold", font.get("bold", False)),
        "align": spec.get("alignment"),
        "line_spacing": spacing.get("value") if spacing.get("type") == "multiple" else None,
        "space_before_lines": (spec.get("spacing") or {}).get("before_lines"),
        "space_after_lines": (spec.get("spacing") or {}).get("after_lines"),
        "first_line_indent_chars": spec.get("first_line_indent_chars"),
        "usage": spec.get("usage"),
    }
    return out


def build_config(data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """把模板 JSON 的原始结构映射为导出所需的格式配置，返回 (config, warnings)。"""
    warnings: list[str] = []
    styles_src = data.get("styles") or {}
    page = data.get("page") or {}

    config: dict[str, Any] = {"page": {}, "styles": {}}
    if page.get("margins_cm"):
        config["page"]["margins_cm"] = page["margins_cm"]
    else:
        warnings.append("page.margins_cm 缺失，导出时将沿用 Word 默认页边距")

    mapping = {
        "normal": "body_text",
        "heading1": "heading1",
        "heading2": "heading2",
        "heading3": "heading3",
    }
    for out_key, src_key in mapping.items():
        if src_key in styles_src:
            config["styles"][out_key] = _build_style(styles_src[src_key])
        else:
            warnings.append(f"styles.{src_key} 缺失，导出时该级样式将沿用 Word 默认格式")

    config["template_file"] = data.get("template")
    config["scope"] = data.get("scope")
    return config, warnings


def load_template(root: Path, filename: str | None = None) -> dict[str, Any]:
    """读取并解析模板 JSON，异常时返回带错误位置（行/列）的友好信息。"""
    candidates: list[str] = []
    if filename:
        target = root / filename
        if not target.is_file():
            return _err(f"模板文件不存在：{filename}", file=filename)
        candidates = [filename]
    else:
        candidates = find_template_files(root)
        if not candidates:
            return {"status": "missing", "message": "工程内未找到模板要求 JSON（如 模板要求.json）"}
        filename = candidates[0]
        target = root / filename

    try:
        text = target.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return _err("模板文件不是 UTF-8 编码，请另存为 UTF-8 后重试", file=filename)
    except OSError as e:
        return _err(f"模板文件读取失败：{e.strerror or e}", file=filename)

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return _err(
            f"JSON 语法错误：第 {e.lineno} 行 第 {e.colno} 列附近：{e.msg}",
            file=filename,
            errors=[f"{filename}:{e.lineno}:{e.colno}: {e.msg}"],
        )

    if not isinstance(data, dict):
        return _err("模板 JSON 顶层应为对象（{...}）", file=filename)

    config, warnings = build_config(data)
    return {
        "status": "ok",
        "file": filename,
        "candidates": candidates,
        "config": config,
        "warnings": warnings,
    }
