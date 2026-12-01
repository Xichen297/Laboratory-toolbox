# -*- coding: utf-8 -*-
"""
Context 构造模块
================
根据检索结果定位论文目录，读取 analysis.json（LLM 对论文的结构化分析结果），
提取关键字段并拼装成给 LLM 使用的上下文文本。

注意：
    - 不读取 paper.md 全文，analysis.json 已经过 LLM 结构化，信息密度高、长度可控；
    - 字段提取做了别名兼容与缺失容错，单篇论文字段缺失不会影响整体流程。
"""

import json
import os


class ContextBuilder:
    """把检索结果转换为 LLM 上下文文本。"""

    # 输出字段顺序（与最终 Prompt 格式对应）
    FIELD_LABELS = (
        "标题",
        "研究方向",
        "关键词",
        "一句话总结",
        "核心问题",
        "方法",
        "创新点",
        "实验结果",
        "不足",
    )

    def __init__(self, base_dir: str | None = None, max_field_len: int = 800):
        """
        参数：
            base_dir:      项目根目录；默认由本文件位置推导（rag 包的上一级）。
                          metadata 中的 paper_path / analysis_path 均为相对该目录的相对路径。
            max_field_len: 单个字段最大输出长度（超出截断），防止上下文过长。
        """
        self._base_dir = base_dir or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.max_field_len = max_field_len
        self.last_skipped = []  # 记录本次构造中被跳过的论文及原因（便于排查）

    # ------------------------------------------------------------------
    # 对外主接口
    # ------------------------------------------------------------------
    def build(self, search_results: list) -> str:
        """
        根据检索结果构造上下文文本。

        参数：
            search_results: PaperRetriever.search() 的返回值（含 paper_path / metadata）
        返回：
            上下文文本，格式：
                论文1：
                标题：...
                研究方向：...
                ...

                论文2：
                ...
            全部论文的 analysis.json 都不可用时返回空字符串。
        """
        self.last_skipped = []
        blocks = []

        for index, item in enumerate(search_results, 1):
            analysis_path = self._resolve_analysis_path(item)
            if analysis_path is None:
                title = item.get("title") or item.get("paper_path") or "未知论文"
                self.last_skipped.append(f"{index}. {title}（未找到 analysis.json）")
                continue

            try:
                with open(analysis_path, encoding="utf-8") as f:
                    analysis = json.load(f)
            except (OSError, ValueError) as e:
                self.last_skipped.append(f"{index}. {analysis_path}（读取失败：{e}）")
                continue

            blocks.append(self._format_paper(index, analysis, item.get("title", "")))

        if self.last_skipped:
            print(f"[ContextBuilder] 跳过 {len(self.last_skipped)} 篇论文：" + "；".join(self.last_skipped))

        return "\n\n".join(blocks)

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------
    def _resolve_analysis_path(self, item: dict) -> str | None:
        """
        定位论文的 analysis.json 绝对路径。
        优先用 metadata.analysis_path（建库时记录），
        失败则用 paper_path 拼接 analysis.json。
        """
        meta = item.get("metadata") or {}

        analysis_path = meta.get("analysis_path") or ""
        if analysis_path:
            candidate = os.path.join(self._base_dir, analysis_path.replace("/", os.sep))
            if os.path.isfile(candidate):
                return candidate

        paper_path = item.get("paper_path") or meta.get("paper_path") or ""
        if paper_path:
            candidate = os.path.join(
                self._base_dir, paper_path.replace("/", os.sep), "analysis.json"
            )
            if os.path.isfile(candidate):
                return candidate
        return None

    def _format_paper(self, index: int, analysis: dict, meta_title: str) -> str:
        """把单篇论文的 analysis.json 格式化为一段上下文。"""
        fields = self._extract_fields(analysis, meta_title)
        lines = [f"论文{index}："]
        for label in self.FIELD_LABELS:
            value = str(fields.get(label, "") or "").strip()
            if value:
                lines.append(f"{label}：{self._truncate(value)}")
        return "\n".join(lines)

    @staticmethod
    def _get(data, *keys):
        """按路径顺序取值，返回第一个非空值；任一层缺失或非字典时返回空字符串。"""
        current = data
        for key in keys:
            if not isinstance(current, dict) or key not in current:
                return ""
            current = current[key]
        return current if current is not None else ""

    @staticmethod
    def _flatten(value, sep: str = "；") -> str:
        """
        把列表/字典结构展平为字符串：
            - 字符串原样返回；
            - 列表逐项展平；项为字典时按候选键名组合取值，
              兼容不同批次 analysis.json 的字段命名
              （如创新点条目的"名称：详细描述"或"创新：详细解释"）；
            - 键名都无法匹配时回退为 JSON 字符串（保证信息不丢失）；
            - 其余类型转字符串。
        """
        # 候选键名组合：依次尝试，取第一个能匹配到内容的组合
        candidate_key_sets = (
            ("名称", "详细描述"),
            ("创新", "详细解释"),
        )
        if not value:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, list):
            parts = []
            for item in value:
                if isinstance(item, str):
                    parts.append(item.strip())
                elif isinstance(item, dict):
                    sub = []
                    for key_set in candidate_key_sets:
                        sub = [str(item[k]).strip() for k in key_set if item.get(k)]
                        if sub:
                            break
                    parts.append("：".join(sub) if sub else json.dumps(item, ensure_ascii=False))
                else:
                    parts.append(str(item).strip())
            return sep.join(p for p in parts if p)
        return str(value).strip()

    def _truncate(self, text: str) -> str:
        """超长字段截断，防止上下文过长。"""
        if self.max_field_len and len(text) > self.max_field_len:
            return text[: self.max_field_len] + "……"
        return text

    def _extract_fields(self, analysis: dict, meta_title: str) -> dict:
        """
        从 analysis.json 提取关键字段。
        部分字段存在多种命名（如"核心问题/研究动机"、"核心方法/核心思想"），
        此处做别名兼容，保证不同批次生成的 analysis.json 都能提取到内容。
        """
        return {
            "标题": self._get(analysis, "基本信息", "标题") or meta_title,
            "研究方向": self._get(analysis, "基本信息", "研究方向"),
            "关键词": self._flatten(self._get(analysis, "基本信息", "关键词"), sep=", "),
            "一句话总结": self._get(analysis, "论文概述", "一句话总结"),
            "核心问题": (
                self._get(analysis, "论文概述", "核心问题")
                or self._get(analysis, "论文概述", "研究动机")
            ),
            "方法": (
                self._get(analysis, "方法分析", "核心方法")
                or self._get(analysis, "方法分析", "核心思想")
            ),
            "创新点": self._flatten(self._get(analysis, "创新点")),
            "实验结果": (
                self._get(analysis, "实验分析", "主要结果")
                or self._get(analysis, "实验分析", "实验结论")
            ),
            "不足": self._flatten(self._get(analysis, "不足与局限")),
        }
