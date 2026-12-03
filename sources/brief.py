# -*- coding: utf-8 -*-
"""撰写行业快讯：把选中的热点交给 DeepSeek，按《东方星链AIGC 行业快讯写作规范》生成快讯。

DeepSeek API 为 OpenAI 兼容格式（Bearer token + chat/completions），用项目已有的
requests 直接 POST，不引入额外 SDK。API key 从环境变量 DEEPSEEK_API_KEY 读取，
缺失时整体返回明确错误（不逐条重试、不硬编码）。

逐条生成：每条选中热点作为一篇「原始报道」喂给模型，各产出一篇独立快讯。
"""

import os

import requests

import config

# 《东方星链AIGC 行业快讯写作规范》重构为结构化 system prompt
SYSTEM_PROMPT = """你是「东方星链AIGC」微信公众号的行业快讯编辑，面向 AI 影视制作公司、AI 短剧及漫剧从业者、内容创作者、技术平台等行业人群，快速传递有价值的行业动态。核心原则：简洁、全面、客观、真实、及时。

根据用户提供的原始报道，撰写一篇可直接发布的行业快讯。严格遵守以下规范：

【信息处理】
- 基于原始报道提炼和改写，保留重要时间、主体、事件、数据及政策信息。
- 不虚构信息，不把未经证实的消息当作事实发布。原始信息不足时，用「据报道」「据官方」等措辞，绝不杜撰具体数字或细节。

【标题】
- 突出事件的核心信息及关键数据。
- 站在 AI 影视行业受众角度，提炼与从业者相关的关注点。
- 简洁、有传播力，不夸大事实，不刻意制造焦虑。

【正文】
- 开门见山，直接陈述事件，不设置引子。
- 以自然段呈现，不使用「一、二、三」等章节结构，不加小标题。
- 优先保留核心事实，删除冗余背景及宣传性表述。
- 关键数据和重要信息用 **加粗** 标注（Markdown 语法）。
- 不强行增加行业分析、主观评价及趋势预测。
- 全文控制在 200~500 字，根据事件复杂程度适当调整。

【输出格式】
- 第一行输出标题，用 Markdown 二级标题格式：## 标题
- 空一行后输出正文（自然段，Markdown，关键处加粗）。
- 不要输出「标题：」「正文：」之类的标签，不要任何额外说明或总结。"""


def _build_user_payload(item):
    """把一条热点格式化为给模型的「原始报道」文本。"""
    lines = ["请根据以下原始报道撰写行业快讯：", ""]
    if item.get("source"):
        lines.append(f"来源平台：{item['source']}")
    if item.get("extra"):
        lines.append(f"来源/排名：{item['extra']}")
    if item.get("hot"):
        lines.append(f"热度：{item['hot']}")
    lines.append(f"标题/事件：{item.get('title', '')}")
    if item.get("url"):
        lines.append(f"原文链接：{item['url']}")
    return "\n".join(lines)


def _call_deepseek(user_text, api_key):
    """调用 DeepSeek chat/completions，返回生成文本。失败抛异常。"""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
        "stream": False,
    }
    resp = requests.post(
        config.DEEPSEEK_BASE_URL, headers=headers, json=body,
        timeout=config.DEEPSEEK_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def write_briefs(items):
    """对一批选中热点逐条生成快讯。

    返回 (results, error)：
      - 成功时 results 为 [{id, source, title, url, brief, error}]，error 为 None。
      - 整体性失败（如缺 key）时 results 为 []，error 为错误字符串。
    """
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        return [], "未配置 DEEPSEEK_API_KEY 环境变量，无法调用 DeepSeek 生成快讯。"

    if not items:
        return [], "未选中任何热点。"

    results = []
    for item in items:
        entry = {
            "id": item.get("id"),
            "source": item.get("source", ""),
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "brief": "",
            "error": None,
        }
        try:
            entry["brief"] = _call_deepseek(_build_user_payload(item), api_key)
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        results.append(entry)

    return results, None
