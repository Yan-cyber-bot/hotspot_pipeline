# -*- coding: utf-8 -*-
"""微博 / 知乎 / 百度 / 抖音 四个平台的热搜抓取。

数据源均在本机实测可用：
  - 微博：v2.xxapi.cn 热搜聚合接口（官方接口需登录 cookie）
  - 知乎：api.zhihu.com 移动端热榜接口（免登录可用）
  - 百度：top.baidu.com 官方 board 接口
  - 抖音：iesdouyin.com 官方 hotsearch 接口
统一返回结构见 _result()。
"""

from datetime import datetime

import config
from sources.http_util import get


def _result(platform, items, error=None):
    meta = config.PLATFORMS[platform]
    limit = meta["limit"]
    items = items[:limit]
    # 回填排名
    for i, it in enumerate(items, 1):
        it.setdefault("rank", i)
    return {
        "platform": platform,
        "name": meta["name"],
        "count": len(items),
        "limit": limit,
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "error": error,
        "items": items,
    }


def fetch_weibo():
    """微博：v2.xxapi.cn 热搜，data 字段 title/hot/url/index。"""
    data, err = get("https://v2.xxapi.cn/api/weibohot")
    if err:
        return _result("weibo", [], err)
    rows = data.get("data") or []
    items = []
    for r in rows:
        title = (r.get("title") or "").strip()
        if not title:
            continue
        items.append({
            "title": title,
            "hot": r.get("hot") or "",
            "url": r.get("url") or f"https://s.weibo.com/weibo?q={title}",
        })
    return _result("weibo", items)


def fetch_zhihu():
    """知乎：api.zhihu.com 移动端热榜，data[].target 含 title/url，detail_text 为热度。"""
    data, err = get("https://api.zhihu.com/topstory/hot-lists/total?limit=50")
    if err:
        return _result("zhihu", [], err)
    rows = data.get("data") or []
    items = []
    for r in rows:
        tgt = r.get("target") or {}
        title = (tgt.get("title") or "").strip()
        if not title:
            continue
        qid = tgt.get("id")
        url = tgt.get("url") or (f"https://www.zhihu.com/question/{qid}" if qid else "")
        # target.url 是 api 域名，转成网页域名
        if url.startswith("https://api.zhihu.com/questions/"):
            url = url.replace("https://api.zhihu.com/questions/",
                              "https://www.zhihu.com/question/")
        items.append({
            "title": title,
            "hot": (r.get("detail_text") or "").strip(),
            "url": url,
        })
    return _result("zhihu", items)


def fetch_baidu():
    """百度：实时榜，列表在 data.cards[0].content[0].content。"""
    data, err = get(
        "https://top.baidu.com/api/board",
        params={"platform": "wise", "tab": "realtime"},
    )
    if err:
        return _result("baidu", [], err)
    items = []
    try:
        cards = data["data"]["cards"]
        rows = []
        for card in cards:
            for block in card.get("content", []):
                # 结构为嵌套：block 本身可能含内层 content
                if isinstance(block, dict) and isinstance(block.get("content"), list):
                    rows.extend(block["content"])
                elif isinstance(block, dict):
                    rows.append(block)
        for r in rows:
            word = r.get("word") or r.get("query") or r.get("desc") or ""
            if not word:
                continue
            items.append({
                "title": word.strip(),
                "hot": r.get("hotScore") or r.get("heat") or "",
                "url": r.get("url") or r.get("rawUrl") or "",
            })
    except (KeyError, TypeError) as exc:
        return _result("baidu", items, f"解析失败: {exc}")
    return _result("baidu", items)


def fetch_douyin():
    """抖音：iesdouyin 热搜榜，word_list 字段 word/hot_value。"""
    data, err = get("https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/")
    if err:
        return _result("douyin", [], err)
    rows = data.get("word_list") or data.get("data") or []
    items = []
    for r in rows:
        word = r.get("word", "").strip()
        if not word:
            continue
        # 抖音热搜无直达链接，构造搜索链接
        items.append({
            "title": word,
            "hot": r.get("hot_value") or "",
            "url": f"https://www.douyin.com/search/{word}",
        })
    return _result("douyin", items)


FETCHERS = {
    "weibo": fetch_weibo,
    "zhihu": fetch_zhihu,
    "baidu": fetch_baidu,
    "douyin": fetch_douyin,
}
