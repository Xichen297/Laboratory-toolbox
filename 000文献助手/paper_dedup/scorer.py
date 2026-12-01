# =========================
# 综合 Match Score
# =========================
# 默认权重: title 0.35 / author 0.25 / abstract 0.30 / year 0.10
# 缺失字段的权重重新归一化（不是机械填 0）:
#   某字段不可用（无 abstract / 无 embedding）时，
#   实际权重 w_i = W_i / (1 - Σ_{j缺失} W_j)
# =========================

from __future__ import annotations

import re

_YEAR_RE = re.compile(r"(\d{4})")


def extract_year(text):
    """从 published_at / year 字符串提取年份数字，找不到返回 None"""
    if not text:
        return None
    m = _YEAR_RE.search(str(text))
    return int(m.group(1)) if m else None


def year_similarity(year_a, year_b):
    """
    年份相似度:
        差 <= 1  -> 1.0
        差 <= 2  -> 0.8
        否则     -> 0.5
    """
    if year_a is None or year_b is None:
        return None
    diff = abs(int(year_a) - int(year_b))
    if diff <= 1:
        return 1.0
    if diff <= 2:
        return 0.8
    return 0.5


def compute_score(similarities, weights):
    """
    综合评分（不包含 identifier 短路分支）。

    similarities: {"title": float|None, "author": float|None,
                   "abstract": float|None, "year": float|None}
    weights:      {"title": 0.35, "author": 0.25, "abstract": 0.30, "year": 0.10}

    返回 (score, used_weights)：
        score: [0, 1]
        used_weights: 实际参与计算的权重（缺失字段已重新归一化）
    """
    available = {
        key: sim for key, sim in similarities.items()
        if sim is not None
    }

    total_weight = sum(weights.get(key, 0.0) for key in available)
    if total_weight == 0.0:
        return 0.0, {}

    used_weights = {}
    score = 0.0
    for key, sim in available.items():
        # 缺失字段权重按比例放大，重新归一化到总和 1.0
        w = weights.get(key, 0.0) / total_weight
        used_weights[key] = round(w, 4)
        score += w * sim

    return round(min(1.0, score), 4), used_weights
