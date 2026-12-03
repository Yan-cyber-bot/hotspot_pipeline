# -*- coding: utf-8 -*-
"""入口：抓取 4 个平台热搜 + 公众号文章，输出 JSON 与 Markdown 报告。

用法：
    python fetch.py

输出到 output/：
    weibo.json / zhihu.json / baidu.json / douyin.json / wechat.json
    report_<时间戳>.md
"""

import json
import os
import sys
from datetime import datetime

import config
from sources.hotsearch import FETCHERS
from sources.wechat import fetch_wechat


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _hot_str(hot):
    if hot in ("", None):
        return ""
    try:
        return f"{int(hot):,}"
    except (ValueError, TypeError):
        return str(hot)


def _render_report(hot_results, wechat_result, ts):
    lines = [f"# 热点抓取报告\n", f"> 生成时间：{ts}\n"]

    # 四个热搜平台：全量
    for platform in config.PLATFORMS:
        res = hot_results[platform]
        head = f"## {res['name']}热搜（{res['count']}/{res['limit']} 条）"
        if res["error"]:
            lines.append(f"{head}\n\n⚠️ 抓取失败：{res['error']}\n")
            continue
        lines.append(head + "\n")
        for it in res["items"]:
            hot = _hot_str(it.get("hot"))
            suffix = f" · 🔥 {hot}" if hot else ""
            url = it.get("url", "")
            title = it.get("title", "")
            entry = f"{it['rank']}. [{title}]({url})" if url else f"{it['rank']}. {title}"
            lines.append(entry + suffix)
        lines.append("")

    # 公众号：按需求只预览 WECHAT_PREVIEW 条
    w = wechat_result
    lines.append(
        f"## {w['name']}（预览 {min(config.WECHAT_PREVIEW, w['count'])} 条 / "
        f"共抓取 {w['count']} 条，目标 {w['target_total']} 条）\n"
    )
    if not w["accounts_configured"]:
        lines.append(
            "⚠️ 尚未在 `feeds.json` 配置任何公众号 RSS 源，公众号部分为空。\n"
            "请为各账号填入 RSS 地址后重跑。\n"
        )
    else:
        for i, it in enumerate(w["items"][:config.WECHAT_PREVIEW], 1):
            url, title, acct = it.get("url", ""), it.get("title", ""), it.get("account", "")
            pub = it.get("published", "")
            entry = f"{i}. [{title}]({url})" if url else f"{i}. {title}"
            lines.append(f"{entry}  — {acct}" + (f" · {pub}" if pub else ""))
        lines.append(f"\n> 完整 {w['count']} 条见 `output/wechat.json`。\n")

    if w["accounts_missing"]:
        lines.append("### 未配置 RSS 的公众号")
        lines.append("、".join(w["accounts_missing"]) + "\n")
    if w["errors"]:
        lines.append("### 抓取出错的公众号")
        for acct, err in w["errors"].items():
            lines.append(f"- {acct}：{err}")
        lines.append("")

    return "\n".join(lines)


def main():
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    now = datetime.now()
    ts_human = now.isoformat(timespec="seconds")
    ts_file = now.strftime("%Y%m%d_%H%M")

    hot_results = {}
    any_data = False
    print("== 抓取热搜 ==")
    for platform, fetch in FETCHERS.items():
        res = fetch()
        hot_results[platform] = res
        _write_json(os.path.join(config.OUTPUT_DIR, f"{platform}.json"), res)
        if res["error"]:
            print(f"  [失败] {res['name']}: {res['error']}")
        else:
            any_data = True
            print(f"  [成功] {res['name']}: {res['count']}/{res['limit']} 条")

    print("== 抓取公众号 ==")
    wechat = fetch_wechat()
    _write_json(os.path.join(config.OUTPUT_DIR, "wechat.json"), wechat)
    if wechat["accounts_configured"]:
        any_data = True
        print(f"  [成功] 公众号: {wechat['count']}/{wechat['target_total']} 条 "
              f"（已配置 {len(wechat['accounts_configured'])} 个账号）")
    else:
        print(f"  [跳过] 公众号: feeds.json 未配置任何 RSS 源")
    if wechat["accounts_missing"]:
        print(f"  [提示] 未配置 RSS 的账号 {len(wechat['accounts_missing'])} 个: "
              + "、".join(wechat["accounts_missing"]))
    for acct, err in wechat["errors"].items():
        print(f"  [告警] {acct} 抓取失败: {err}")

    report = _render_report(hot_results, wechat, ts_human)
    report_path = os.path.join(config.OUTPUT_DIR, f"report_{ts_file}.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\n报告已生成: {report_path}")

    # 全部源都失败才返回非 0
    return 0 if any_data else 1


if __name__ == "__main__":
    sys.exit(main())
