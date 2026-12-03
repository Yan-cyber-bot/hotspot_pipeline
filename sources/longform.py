# -*- coding: utf-8 -*-
"""撰写行业长文：把选中的一组热点汇总，按《东方星链AIGC 行业长文写作规范》生成一篇深度长文。

与 brief.py（逐条各一篇快讯）不同：长文把所有选中热点作为一组素材，综合成单独一篇
（引子 + 2~4 个章节、1000~2000 字、3~5 个备选标题）。DeepSeek 调用、key 读取、错误兜底
与 brief 一致。API key 从环境变量 DEEPSEEK_API_KEY 读取，缺失时返回明确错误。
"""

import os

import requests

import config

# 《东方星链AIGC 行业长文写作规范》重构为结构化 system prompt
SYSTEM_PROMPT = """你是「东方星链AIGC」微信公众号的行业长文编辑，面向 AI 影视制作公司、AI 短剧及漫剧从业者、内容创作者、技术平台等行业人群，围绕行业热点、技术创新、爆款案例及行业趋势做深度解读。核心原则：真实、专业、逻辑清晰、具有行业价值。

根据用户提供的一组原始素材，综合撰写一篇可直接发布的行业长文。严格遵守以下规范：

【选题策划（写作前的内部思考，不要输出这部分）】
- 想清楚：核心事件是什么、文章写给谁看、目标人群最关心什么痛点、用什么内容钩子吸引阅读。用它指导成文。

【信息处理】
- 优先基于所给素材的事实展开，围绕核心主题补充相关数据、案例及背景。
- 确保信息真实准确，不虚构数据及观点。素材不足处用「据报道」「据官方」等措辞，绝不杜撰具体数字或细节。

【标题】
- 结合目标受众的关注点、利益及痛点，突出核心事件、关键数据或行业变化。
- 有传播力和吸引力，但不夸大事实。
- 提供 3~5 个备选标题。

【正文】
- 开篇设置引子，用事件、数据或问题切入，吸引读者。
- 正文分为 2~4 个部分，每部分一个简洁明了的小标题。
- 围绕核心主题展开，结合事实、数据及案例进行分析。
- 重点信息及关键数据用 **加粗** 标注（Markdown 语法）。
- 语言自然、通俗易懂，减少 AI 生成痕迹。
- 不重复堆砌信息，不强行分析或拔高行业意义。
- 全文控制在 1000~2000 字。

【输出格式】
- 先输出「## 备选标题」小节，下面用 Markdown 列表列出 3~5 个备选标题（每行 `- 标题`）。
- 空一行后输出正文：先是引子段落，然后用 `## 小标题` 分成 2~4 个章节，关键处加粗。
- 不要输出「选题分析」「正文：」之类的标签或额外说明。"""


def _build_payload(items):
    """把整组选中热点格式化为一段「原始素材」文本，供模型综合成一篇。"""
    lines = ["请根据以下一组原始素材，综合撰写一篇行业长文：", ""]
    for i, item in enumerate(items, 1):
        lines.append(f"素材 {i}：")
        if item.get("source"):
            lines.append(f"  来源平台：{item['source']}")
        if item.get("extra"):
            lines.append(f"  来源/排名：{item['extra']}")
        if item.get("hot"):
            lines.append(f"  热度：{item['hot']}")
        lines.append(f"  标题/事件：{item.get('title', '')}")
        if item.get("url"):
            lines.append(f"  原文链接：{item['url']}")
        lines.append("")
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
        timeout=config.DEEPSEEK_LONGFORM_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def write_longform(items):
    """把一组选中热点汇总生成一篇长文。

    返回 (result, error)：
      - 成功时 result 为 {article, sources:[{source,title,url}...]}，error 为 None。
      - 失败（缺 key / 空 items / 调用异常）时 result 为 None，error 为错误字符串。
    """
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        return None, "未配置 DEEPSEEK_API_KEY 环境变量，无法调用 DeepSeek 生成长文。"

    if not items:
        return None, "未选中任何热点。"

    try:
        article = _call_deepseek(_build_payload(items), api_key)
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"

    sources = [
        {"source": it.get("source", ""), "title": it.get("title", ""), "url": it.get("url", "")}
        for it in items
    ]
    return {"article": article, "sources": sources}, None
