# -*- coding: utf-8 -*-
"""行业媒体文章抓取：按媒体名做新闻检索，取其相关报道标题与链接。

背景：微信官方无公开文章列表接口，搜狗微信路由反爬严重，无法直接抓取
公众号原文推文列表。退而求其次，用新闻检索命中各媒体名的相关报道。

双后端 + 自动降级：
  1. 首选 Google 新闻 RSS —— 质量更好、不封 IP、自带发布时间；需网络可达。
  2. 兜底 百度新闻 HTML —— 国内可直连，但批量检索易触发 IP 级风控。
每家媒体先试 Google，失败（网络不可达等）再回落百度，哪个先有结果用哪个。

这是「有损」方案：拿到的是「提到该媒体名的新闻」，不一定是该公众号自己
发布的推文。名字独特的号（如「短剧自习室」「新腕儿」）相关度较好；大公司/
大媒体名（如「快手」）会混入公司新闻，已做脏数据过滤但无法全部剔除。
单家媒体两个后端都失败时优雅跳过并告警。
"""

import time
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

import config

# 每家媒体最多取的条数（不参与整体 WECHAT_TOTAL 截断，否则靠后媒体会被挤掉）
PER_MEDIA = 5

# 媒体之间的请求间隔（秒）：主要为百度兜底时降低风控概率
_REQUEST_INTERVAL = 1.5

_GOOGLE_NEWS = (
    "https://news.google.com/rss/search?q={q}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
)
_BAIDU_NEWS = "https://news.baidu.com/ns?word={q}&tn=news&rn=20"

# 百度需完整浏览器头，否则返回「百度安全验证」页而非结果
_HEADERS = {
    "User-Agent": config.USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://news.baidu.com/",
}

# 官网首页标语等脏数据特征：命中其一即丢弃该标题
_JUNK_MARKERS = ("ThePaper.cn", "专注时政与思想")


def _looks_like_junk(title, media):
    """判断标题是否为无效脏数据（官网标语、恰好等于媒体名等）。"""
    if not title:
        return True
    if title == media:
        return True
    for mark in _JUNK_MARKERS:
        if mark in title:
            return True
    return False


def _parse_date(text):
    """把 RSS pubDate 解析为 datetime，失败返回 None。"""
    if not text:
        return None
    try:
        return parsedate_to_datetime(text.strip())
    except (TypeError, ValueError):
        return None


def _search_google(media):
    """Google 新闻 RSS 检索，返回 [(title, url, pubDate), ...]。失败抛异常。"""
    url = _GOOGLE_NEWS.format(q=quote(media))
    resp = requests.get(
        url, headers={"User-Agent": config.USER_AGENT},
        timeout=config.REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    root = ElementTree.fromstring(resp.text)
    results = []
    seen = set()
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not link or _looks_like_junk(title, media):
            continue
        if title in seen:
            continue
        seen.add(title)
        results.append((title, link, pub))
    return results


def _search_baidu(media):
    """百度新闻 HTML 检索，返回 [(title, url, ""), ...]。失败抛异常。"""
    url = _BAIDU_NEWS.format(q=quote(media))
    resp = requests.get(url, headers=_HEADERS, timeout=config.REQUEST_TIMEOUT)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    html = resp.text
    if "百度安全验证" in html or len(html) < 4000:
        raise RuntimeError("命中百度安全验证页（IP 风控）")
    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen = set()
    for a in soup.select("h3 a"):
        title = a.get_text(strip=True)
        link = (a.get("href") or "").strip()
        if not link or _looks_like_junk(title, media):
            continue
        if title in seen:
            continue
        seen.add(title)
        results.append((title, link, ""))
    return results


def _search(media):
    """先 Google 后百度。返回 (results, backend)；两者都失败则抛出最后错误。"""
    try:
        results = _search_google(media)
        if results:
            return results, "google"
    except Exception as exc:
        google_err = f"Google: {type(exc).__name__}: {exc}"
    else:
        google_err = "Google: 无结果"

    # Google 失败或空 → 百度兜底
    try:
        results = _search_baidu(media)
        return results, "baidu"
    except Exception as exc:
        raise RuntimeError(f"{google_err}；百度: {type(exc).__name__}: {exc}")


def fetch_wechat():
    """按媒体名检索新闻（Google 优先、百度兜底），每家取前 PER_MEDIA 条。

    保留原返回结构，fetch.py 与报告渲染无需改动：
      - accounts_configured：成功检索到结果的媒体
      - accounts_missing：检索成功但无有效结果的媒体
      - errors：两个后端都失败的媒体 → 错误信息
    """
    all_items = []
    hit = []       # 检索到结果
    empty = []     # 两个后端都通但无有效结果
    errors = {}

    for idx, media in enumerate(config.WECHAT_ACCOUNTS):
        if idx > 0:
            time.sleep(_REQUEST_INTERVAL)
        try:
            results, backend = _search(media)
        except Exception as exc:
            errors[media] = str(exc)
            print(f"  [告警] {media} 检索失败，已跳过：{exc}")
            continue

        if not results:
            empty.append(media)
            continue

        hit.append(media)
        for title, link, pub in results[:PER_MEDIA]:
            all_items.append({
                "account": media,
                "title": title,
                "url": link,
                "published": pub,
                "backend": backend,
            })

    return {
        "source": "wechat",
        "name": "公众号行业媒体",
        "count": len(all_items),
        "target_total": config.WECHAT_TOTAL,
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "accounts_configured": hit,
        "accounts_missing": empty,
        "errors": errors,
        "items": all_items,
    }
