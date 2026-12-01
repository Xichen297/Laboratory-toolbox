# =========================
# 标题相似度匹配
# =========================
# 指标:
#   1. 归一化精确匹配（最高优先级，命中直接 1.0）
#   2. Token Jaccard
#   3. 字符序列相似度（difflib.SequenceMatcher，对 token 序列计算）
#   4. TF-IDF 余弦（sklearn；语料为全库标题，可缓存）
# 组合: 0.4*Jaccard + 0.35*Sequence + 0.25*TFIDF
# =========================

from __future__ import annotations

import difflib

from .normalizer import normalize_title

try:
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    _HAS_SKLEARN = True
except ImportError:
    _HAS_SKLEARN = False


class TitleMatcher:
    """标题相似度匹配器（带 TF-IDF 语料缓存）"""

    def __init__(self, weights=None):
        """
        weights: {"jaccard": 0.4, "sequence": 0.35, "tfidf": 0.25}
        """
        self.weights = weights or {"jaccard": 0.4, "sequence": 0.35, "tfidf": 0.25}
        self._corpus = []           # 语料（全库归一化标题）
        self._vectorizer = None     # 缓存 TfidfVectorizer
        self._matrix = None         # 缓存 TF-IDF 矩阵

    # ---------- TF-IDF 语料 ----------

    def set_corpus(self, titles):
        """设置语料（如全库标题），重复调用会重建缓存"""
        self._corpus = list(titles)
        self._vectorizer = None
        self._matrix = None

    def _tfidf_cosine(self, title_norm_a, title_norm_b):
        """基于语料的 TF-IDF 余弦；无语料时退化为词频余弦"""
        if not _HAS_SKLEARN:
            return self._token_cosine(title_norm_a, title_norm_b)

        try:
            # 语料非空：只 fit 一次并缓存矩阵，新标题仅做 transform（全库比对才跑得动）
            if self._corpus:
                if self._matrix is None:
                    self._vectorizer = TfidfVectorizer(max_features=10000)
                    self._matrix = self._vectorizer.fit_transform(self._corpus)
                vec = self._vectorizer.transform([title_norm_a, title_norm_b])
            else:
                # 语料为空：单对文档直接 fit（一次性，不缓存）
                vec = TfidfVectorizer(max_features=10000).fit_transform(
                    [title_norm_a, title_norm_b]
                )
            va = vec[0].toarray()[0]
            vb = vec[1].toarray()[0]
        except ValueError:
            # 语料全为空/单 token 等极端情况，退化为词频余弦
            return self._token_cosine(title_norm_a, title_norm_b)

        na = float(np.linalg.norm(va))
        nb = float(np.linalg.norm(vb))
        if na == 0.0 or nb == 0.0:
            return 0.0
        return float(np.dot(va, vb) / (na * nb))

    @staticmethod
    def _token_cosine(title_norm_a, title_norm_b):
        """无语料时的退化实现：token 词频余弦"""
        ta = title_norm_a.split()
        tb = title_norm_b.split()
        if not ta or not tb:
            return 0.0
        tokens = set(ta) | set(tb)
        va = [ta.count(t) for t in tokens]
        vb = [tb.count(t) for t in tokens]
        na = float(sum(x * x for x in va)) ** 0.5
        nb = float(sum(x * x for x in vb)) ** 0.5
        if na == 0.0 or nb == 0.0:
            return 0.0
        return sum(a * b for a, b in zip(va, vb)) / (na * nb)

    # ---------- 指标 ----------

    @staticmethod
    def _jaccard(tokens_a, tokens_b):
        """Token Jaccard 相似度"""
        sa, sb = set(tokens_a), set(tokens_b)
        if not sa and not sb:
            return 1.0
        if not sa or not sb:
            return 0.0
        return len(sa & sb) / len(sa | sb)

    @staticmethod
    def _sequence(tokens_a, tokens_b):
        """Token 序列相似度（difflib，对顺序敏感）"""
        if not tokens_a and not tokens_b:
            return 1.0
        if not tokens_a or not tokens_b:
            return 0.0
        return difflib.SequenceMatcher(None, tokens_a, tokens_b).ratio()

    # ---------- 对外接口 ----------

    def similarity(self, title_a, title_b):
        """
        计算两标题相似度 [0, 1]。
        归一化精确相等 -> 1.0（短路）；
        否则 0.4*Jaccard + 0.35*Sequence + 0.25*TFIDF。
        任一标题为空返回 None（由调用方按"字段缺失"处理）。
        """
        na = normalize_title(title_a)
        nb = normalize_title(title_b)
        if not na or not nb:
            return None

        if na == nb:
            return 1.0

        tokens_a, tokens_b = na.split(), nb.split()

        jac = self._jaccard(tokens_a, tokens_b)
        seq = self._sequence(tokens_a, tokens_b)
        tfidf = self._tfidf_cosine(na, nb)

        score = (
            self.weights["jaccard"] * jac
            + self.weights["sequence"] * seq
            + self.weights["tfidf"] * tfidf
        )
        return round(min(1.0, score), 4)
