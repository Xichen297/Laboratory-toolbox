# =========================
# 作者相似度匹配
# =========================
# 作者名规范化: "Y. Zhang" / "Yong Zhang" / "Zhang, Yong" 尽可能统一。
# 相似度 = 0.5*首作者 + 0.5*其余作者最优配对均值（首作者权重更高）。
# 单 token 比较规则: 精确相等，或缩写是前缀（"y" vs "yong"）。
# =========================

from __future__ import annotations

from .normalizer import author_tokens, normalize_author


def _token_similar(a, b):
    """两个作者 token 是否视为同一人：相等，或一个是另一个的前缀（缩写）"""
    if a == b:
        return True
    if len(a) == 1 and b.startswith(a):
        return True
    if len(b) == 1 and a.startswith(b):
        return True
    return False


def author_pair_similarity(name_a, name_b):
    """
    单个作者名对的相似度 [0, 1]。
    归一化后 token 集合逐一比较，取匹配率（允许缩写）。
    """
    ta = author_tokens(name_a)
    tb = author_tokens(name_b)
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0

    matched = 0
    for token in ta:
        if any(_token_similar(token, x) for x in tb):
            matched += 1
    # 取双向匹配率的平均值
    ratio_a = matched / len(ta)
    matched_b = 0
    for token in tb:
        if any(_token_similar(token, x) for x in ta):
            matched_b += 1
    ratio_b = matched_b / len(tb)
    return round((ratio_a + ratio_b) / 2, 4)


def _greedy_optimal_pairs(list_a, list_b):
    """贪心最优配对：每次取当前相似度最高的一对，返回配对相似度列表"""
    pairs = []
    rest_a, rest_b = list(list_a), list(list_b)
    while rest_a and rest_b:
        best, best_pair = -1.0, (0, 0)
        for i, a in enumerate(rest_a):
            for j, b in enumerate(rest_b):
                s = author_pair_similarity(a, b)
                if s > best:
                    best, best_pair = s, (i, j)
        pairs.append(best)
        rest_a.pop(best_pair[0])
        rest_b.pop(best_pair[1])
    return pairs


def author_similarity(authors_a, authors_b, first_author_weight=0.5):
    """
    作者列表相似度 [0, 1]。

    score = w * first_author_sim + (1-w) * 其余作者最优配对均值
    任一列表为空返回 None（字段缺失，由调用方降权处理）。
    """
    list_a = [normalize_author(a) for a in (authors_a or []) if normalize_author(a)]
    list_b = [normalize_author(b) for b in (authors_b or []) if normalize_author(b)]

    if not list_a or not list_b:
        return None

    # 首作者相似度
    first_sim = author_pair_similarity(list_a[0], list_b[0])

    # 两侧都只有 1 位作者：首作者相似即整体相似
    if len(list_a) == 1 and len(list_b) == 1:
        return round(min(1.0, first_sim), 4)

    # 其余作者最优配对均值（某一侧无其余作者时视为不匹配）
    rest_sim = 0.0
    if len(list_a) > 1 and len(list_b) > 1:
        pairs = _greedy_optimal_pairs(list_a[1:], list_b[1:])
        rest_sim = sum(pairs) / len(pairs)

    score = (
        first_author_weight * first_sim
        + (1.0 - first_author_weight) * rest_sim
    )
    return round(min(1.0, score), 4)
