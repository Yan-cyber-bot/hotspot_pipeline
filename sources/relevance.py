# -*- coding: utf-8 -*-
"""热点相关度打分、热度解析与排序。

相关度用 TF-IDF + 余弦相似度（scikit-learn）：把 22 个关键词拼成一个「主题查询
文档」，用字符级 n-gram（char_wb）向量化所有标题，算每条标题与主题的余弦相似度。
字符级 n-gram 绕开中文分词（项目无 jieba），对「AI短剧」「短剧出海」等短词有区分度。

缺 scikit-learn 时降级为纯 Python 字符 n-gram 覆盖率打分，保证功能不整体失败。

排序：相似度为主、热度为辅，字典序 (score 降序, 组内归一化热度 降序)。
不相关标注：零分优先 + 补足 IRRELEVANT_RATIO（排序后尾部一段连续区）。
"""

import math
import re

import config

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    _HAS_SKLEARN = True
except ImportError:
    _HAS_SKLEARN = False


def _norm(text):
    """基础归一化：转小写、压缩空白。"""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _char_ngrams(text, lo, hi):
    """生成字符 n-gram 集合（去空白后），用于降级打分。"""
    s = re.sub(r"\s+", "", _norm(text))
    grams = set()
    for n in range(lo, hi + 1):
        if len(s) < n:
            if s:
                grams.add(s)
            continue
        for i in range(len(s) - n + 1):
            grams.add(s[i:i + n])
    return grams


def _score_titles_fallback(titles, keywords):
    """降级打分：关键词侧字符 n-gram 覆盖率（无 sklearn 时）。"""
    lo, hi = config.TFIDF_NGRAM
    kw_grams = set()
    for kw in keywords:
        kw_grams |= _char_ngrams(kw, lo, hi)
    scores = []
    for t in titles:
        t_grams = _char_ngrams(t, lo, hi)
        if not kw_grams:
            scores.append(0)
            continue
        cover = len(kw_grams & t_grams) / len(kw_grams)
        # 单条标题只会命中少数关键词，覆盖率天然偏低，放大后再截断
        scores.append(min(100, round(cover * 100 * 6)))
    return scores


def score_titles(titles, keywords=None):
    """对一批标题打相关度分，返回 list[int]（0~100）。

    批量向量化（一次 fit），避免逐条重复计算。低于 SCORE_FLOOR 的归零。
    """
    keywords = keywords if keywords is not None else config.RELEVANCE_KEYWORDS
    if not titles:
        return []

    if _HAS_SKLEARN:
        # 关键词各自作为一个文档，标题与每个关键词分别算余弦相似度后取最高分。
        # 不把关键词拼成一个大文档——否则单条标题只匹配一两个词，会被其余无关
        # 关键词稀释，导致「IP改编」这类整词命中也拿不到高分。
        kw_docs = [_norm(k) for k in keywords]
        title_docs = [_norm(t) for t in titles]
        vectorizer = TfidfVectorizer(
            analyzer="char_wb", ngram_range=config.TFIDF_NGRAM, min_df=1,
        )
        try:
            matrix = vectorizer.fit_transform(kw_docs + title_docs)
            kw_mat = matrix[:len(kw_docs)]
            title_mat = matrix[len(kw_docs):]
            sims = cosine_similarity(title_mat, kw_mat)  # (n_titles, n_keywords)
            scores = [round(float(row.max()) * 100) for row in sims]
        except ValueError:
            # 语料全空等极端情况
            scores = [0] * len(titles)
    else:
        scores = _score_titles_fallback(titles, keywords)

    return [s if s >= config.SCORE_FLOOR else 0 for s in scores]


def parse_hot(hot, source=None):
    """把 hot 字段解析为数值；无法解析（空串等）返回 None。

    抖音为纯整数；微博/知乎为带「万/亿」的字符串（"113万"→1130000，
    "2266 万热度"→22660000）；百度/公众号为空串 → None。
    """
    if hot in ("", None):
        return None
    if isinstance(hot, (int, float)):
        return float(hot)
    text = str(hot)
    m = re.search(r"(\d+(?:\.\d+)?)", text)
    if not m:
        return None
    value = float(m.group(1))
    if "亿" in text:
        value *= 1e8
    elif "万" in text:
        value *= 1e4
    return value


def _normalize_hot(items):
    """按 source 组内 min-max 把 hot_value 归一化到 hot_norm（0~1）。

    组内只有一条或全相等给 0.5；无热度的条目（hot_value is None）给 0。
    """
    by_source = {}
    for it in items:
        by_source.setdefault(it["source"], []).append(it)

    for group in by_source.values():
        vals = [it["hot_value"] for it in group if it["hot_value"] is not None]
        if vals:
            lo, hi = min(vals), max(vals)
        for it in group:
            v = it["hot_value"]
            if v is None:
                it["hot_norm"] = 0.0
            elif not vals or hi == lo:
                it["hot_norm"] = 0.5
            else:
                it["hot_norm"] = (v - lo) / (hi - lo)


def rank_and_flag(items):
    """就地计算 score/hot_value/hot_norm、排序、标 is_relevant，返回排好序的列表。

    排序键 (-score, -hot_norm)：相似度为主、热度为辅。
    不相关标注：零分优先 + 补足 IRRELEVANT_RATIO（排序后必在尾部连续区）。
    """
    if not items:
        return items

    scores = score_titles([it.get("title", "") for it in items])
    for it, sc in zip(items, scores):
        it["score"] = sc
        it["hot_value"] = parse_hot(it.get("hot", ""), it.get("source"))

    _normalize_hot(items)

    items.sort(key=lambda it: (-it["score"], -it["hot_norm"]))

    n = len(items)
    need = math.ceil(n * config.IRRELEVANT_RATIO)
    zero_count = sum(1 for it in items if it["score"] == 0)
    cut = max(need, zero_count)          # 尾部判为不相关的条数
    cut = min(cut, n)
    relevant_count = n - cut
    for i, it in enumerate(items):
        it["is_relevant"] = i < relevant_count

    return items
