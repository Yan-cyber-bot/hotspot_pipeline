# -*- coding: utf-8 -*-
"""热点抓取的网页可视化。

启动：
    python app.py
然后浏览器打开 http://127.0.0.1:5000

功能：
    - 「爬取热点」按钮：实时调用四平台热搜 + 公众号行业媒体检索，
      合并为统一列表（每条标注来源 / 标题 / 链接）返回前端。
    - 每条热点左侧复选框，支持「全选 / 全不选」。
    - 「确定」按钮：在下方生成只含选中热点的列表。
抓取同时也把各来源 JSON 落到 output/（复用 fetch.py 的写文件约定）。
"""

import json
import os
from datetime import datetime

from flask import Flask, jsonify, render_template_string, request

import config
from sources.brief import write_briefs
from sources.hotsearch import FETCHERS
from sources.longform import write_longform
from sources.relevance import rank_and_flag
from sources.wechat import fetch_wechat

app = Flask(__name__)


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _crawl_all():
    """跑全部来源，落 output/，并合并成统一的扁平热点列表返回。

    返回每条：{id, source, title, url, hot, extra}
      - source：来源名（微博/知乎/百度/抖音/公众号行业媒体）
      - hot：热度字符串（热搜有，公众号为空）
      - extra：补充信息（公众号为账号名，热搜为排名）
    """
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    merged = []
    errors = {}
    idx = 0

    # 四个热搜平台
    for platform, fetch in FETCHERS.items():
        res = fetch()
        _write_json(os.path.join(config.OUTPUT_DIR, f"{platform}.json"), res)
        if res["error"]:
            errors[res["name"]] = res["error"]
            continue
        for it in res["items"]:
            hot = it.get("hot")
            merged.append({
                "id": idx,
                "source": res["name"],
                "title": it.get("title", ""),
                "url": it.get("url", ""),
                "hot": "" if hot in ("", None) else str(hot),
                "extra": f"#{it.get('rank', '')}",
            })
            idx += 1

    # 公众号行业媒体
    wechat = fetch_wechat()
    _write_json(os.path.join(config.OUTPUT_DIR, "wechat.json"), wechat)
    for name, err in wechat.get("errors", {}).items():
        errors[f"公众号·{name}"] = err
    for it in wechat["items"]:
        merged.append({
            "id": idx,
            "source": wechat["name"],
            "title": it.get("title", ""),
            "url": it.get("url", ""),
            "hot": "",
            "extra": it.get("account", ""),
        })
        idx += 1

    # 相关度打分 + 排序 + 标注不相关（就地，返回已排序列表）
    rank_and_flag(merged)
    relevant = sum(1 for it in merged if it.get("is_relevant"))

    return {
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "total": len(merged),
        "relevant": relevant,
        "irrelevant": len(merged) - relevant,
        "errors": errors,
        "items": merged,
    }


@app.route("/")
def index():
    return render_template_string(PAGE)


@app.route("/api/crawl", methods=["POST"])
def api_crawl():
    try:
        return jsonify(_crawl_all())
    except Exception as exc:  # 兜底：任何意外都返回结构化错误而非 500 空页
        return jsonify({"error": f"{type(exc).__name__}: {exc}",
                        "items": [], "total": 0}), 500


@app.route("/api/brief", methods=["POST"])
def api_brief():
    """收前端传来的选中热点数组，逐条调用 DeepSeek 生成行业快讯。"""
    try:
        payload = request.get_json(silent=True) or {}
        items = payload.get("items") or []
        if not items:
            return jsonify({"error": "未选中任何热点。", "briefs": []}), 400
        results, err = write_briefs(items)
        if err:
            return jsonify({"error": err, "briefs": []}), 500
        return jsonify({"briefs": results})
    except Exception as exc:
        return jsonify({"error": f"{type(exc).__name__}: {exc}",
                        "briefs": []}), 500


@app.route("/api/longform", methods=["POST"])
def api_longform():
    """收前端传来的选中热点数组，汇总调用 DeepSeek 生成一篇行业长文。"""
    try:
        payload = request.get_json(silent=True) or {}
        items = payload.get("items") or []
        if not items:
            return jsonify({"error": "未选中任何热点。", "article": ""}), 400
        result, err = write_longform(items)
        if err:
            return jsonify({"error": err, "article": ""}), 500
        return jsonify(result)
    except Exception as exc:
        return jsonify({"error": f"{type(exc).__name__}: {exc}",
                        "article": ""}), 500


# ---------------------------------------------------------------------------
# 前端：单页，无外部依赖，内联 CSS/JS
# ---------------------------------------------------------------------------
PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>热点抓取</title>
<style>
  :root {
    --bg: #f5f6f8; --card: #fff; --line: #e3e6ea; --text: #1f2328;
    --muted: #6a737d; --accent: #2563eb; --accent-d: #1d4ed8;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--text);
    font: 14px/1.6 -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;
  }
  header {
    position: sticky; top: 0; z-index: 10; background: var(--card);
    border-bottom: 1px solid var(--line); padding: 14px 20px;
    display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  }
  h1 { font-size: 17px; margin: 0 12px 0 0; }
  .wrap { max-width: 980px; margin: 0 auto; padding: 18px 20px 60px; }
  button {
    font: inherit; border: 1px solid var(--line); background: var(--card);
    color: var(--text); padding: 7px 14px; border-radius: 7px; cursor: pointer;
  }
  button:hover { border-color: var(--accent); color: var(--accent); }
  button:disabled { opacity: .5; cursor: not-allowed; }
  button.primary {
    background: var(--accent); border-color: var(--accent); color: #fff;
  }
  button.primary:hover { background: var(--accent-d); color: #fff; }
  .status { color: var(--muted); font-size: 13px; }
  .toolbar {
    display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
    margin: 4px 0 14px;
  }
  .count-badge {
    margin-left: auto; color: var(--muted); font-size: 13px;
  }
  ul.list { list-style: none; margin: 0; padding: 0; }
  ul.list li {
    display: flex; align-items: flex-start; gap: 10px; padding: 9px 12px;
    background: var(--card); border: 1px solid var(--line);
    border-radius: 8px; margin-bottom: 7px;
  }
  ul.list li:hover { border-color: #cfd6de; }
  ul.list input[type=checkbox] { margin-top: 4px; width: 16px; height: 16px; cursor: pointer; }
  .src {
    flex: none; font-size: 12px; padding: 1px 8px; border-radius: 999px;
    color: #fff; white-space: nowrap; margin-top: 2px;
  }
  .src-weibo { background: #e6162d; }
  .src-zhihu { background: #0066ff; }
  .src-baidu { background: #2932e1; }
  .src-douyin { background: #000; }
  .src-wechat { background: #07c160; }
  .src-other { background: #888; }
  .body { flex: 1; min-width: 0; }
  .body a { color: var(--text); text-decoration: none; }
  .body a:hover { color: var(--accent); text-decoration: underline; }
  .meta { color: var(--muted); font-size: 12px; margin-top: 2px; }
  .hot { color: #e6162d; }
  .score {
    color: var(--accent); font-weight: 600;
    background: #eef3ff; padding: 0 6px; border-radius: 4px;
  }
  li.fold-head {
    display: block; cursor: pointer; color: var(--muted);
    background: #f0f1f3; border: 1px dashed var(--line); border-radius: 8px;
    padding: 9px 12px; margin: 10px 0 7px; user-select: none; font-size: 13px;
  }
  li.fold-head:hover { color: var(--accent); border-color: var(--accent); }
  li.fold-head #foldIcon { display: inline-block; width: 14px; }
  li.fold-box {
    display: none; padding: 0; margin: 0; border: none; background: none;
  }
  li.fold-box ul.list li { opacity: .72; }
  li.fold-box ul.list li:hover { opacity: 1; }
  .brief-card {
    background: var(--card); border: 1px solid var(--line);
    border-radius: 10px; padding: 14px 18px; margin-bottom: 12px;
  }
  .brief-title { font-size: 16px; margin: 0 0 8px; color: var(--text); }
  .brief-body { color: var(--text); }
  .brief-body p { margin: 0 0 8px; }
  .brief-body strong { color: var(--accent-d); }
  .brief-src { color: var(--muted); font-size: 12px; margin-top: 8px; }
  #briefResult h2 button { vertical-align: middle; font-size: 13px; }
  .longform-card {
    background: var(--card); border: 1px solid var(--line);
    border-radius: 10px; padding: 18px 22px; margin-bottom: 12px;
  }
  .longform-card h3 { font-size: 17px; margin: 18px 0 8px; color: var(--text); }
  .longform-card h3:first-child { margin-top: 0; }
  .longform-card p { margin: 0 0 10px; line-height: 1.75; }
  .longform-card strong { color: var(--accent-d); }
  .brief-src ul { margin: 4px 0 0; padding-left: 18px; }
  section.result {
    margin-top: 26px; padding-top: 18px; border-top: 2px dashed var(--line);
  }
  section.result h2 { font-size: 15px; }
  .empty { color: var(--muted); padding: 30px; text-align: center; }
  .errbox {
    background: #fff4f4; border: 1px solid #f3c2c2; color: #a12;
    border-radius: 8px; padding: 10px 12px; margin-bottom: 14px; font-size: 13px;
  }
  .spinner {
    width: 15px; height: 15px; border: 2px solid var(--line);
    border-top-color: var(--accent); border-radius: 50%;
    display: inline-block; animation: spin .7s linear infinite; vertical-align: -2px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
<header>
  <h1>🔥 热点抓取</h1>
  <button id="btnCrawl" class="primary" onclick="crawl()">爬取热点</button>
  <span id="status" class="status">点「爬取热点」开始，实时抓取需约 30~60 秒。</span>
</header>

<div class="wrap">
  <div id="errbox"></div>

  <div class="toolbar" id="toolbar" style="display:none">
    <button onclick="selectAll(true)">全选</button>
    <button onclick="selectAll(false)">全不选</button>
    <button class="primary" onclick="confirmPick()">确定（生成选中列表）</button>
    <span class="count-badge" id="countBadge"></span>
  </div>

  <ul class="list" id="list"></ul>

  <section class="result" id="result" style="display:none">
    <h2>
      已选中的热点（<span id="pickCount">0</span> 条）
      <button class="primary" id="btnBrief" onclick="writeBrief()" style="margin-left:10px">✍ 撰写快讯</button>
      <button class="primary" id="btnLongform" onclick="writeLongform()" style="margin-left:6px">📄 撰写长文</button>
      <span id="briefStatus" class="status"></span>
      <span id="longformStatus" class="status"></span>
    </h2>
    <ul class="list" id="picked"></ul>
  </section>

  <section class="result" id="briefResult" style="display:none">
    <h2>生成的行业快讯（<span id="briefCount">0</span> 篇）</h2>
    <div id="briefs"></div>
  </section>

  <section class="result" id="longformResult" style="display:none">
    <h2>生成的行业长文</h2>
    <div id="longform"></div>
  </section>
</div>

<script>
let DATA = [];
let PICKED = [];   // 最近一次「确定」生成的选中热点，供撰写快讯复用

const SRC_CLASS = {
  "微博": "src-weibo", "知乎": "src-zhihu", "百度": "src-baidu",
  "抖音": "src-douyin", "公众号行业媒体": "src-wechat",
};
function srcClass(name) { return SRC_CLASS[name] || "src-other"; }
function esc(s) {
  return (s || "").replace(/[&<>"']/g, c => (
    {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
}

function itemRow(it, withCheckbox) {
  const cls = srcClass(it.source);
  const titleHtml = it.url
    ? `<a href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.title)}</a>`
    : esc(it.title);
  const metaBits = [];
  metaBits.push(`<span class="score">相关度 ${it.score ?? 0}</span>`);
  if (it.extra) metaBits.push(esc(it.extra));
  if (it.hot) metaBits.push(`<span class="hot">🔥 ${esc(it.hot)}</span>`);
  const meta = `<div class="meta">${metaBits.join(" · ")}</div>`;
  const check = withCheckbox
    ? `<input type="checkbox" value="${it.id}" onchange="updateCount()">` : "";
  return `<li>${check}
    <span class="src ${cls}">${esc(it.source)}</span>
    <div class="body">${titleHtml}${meta}</div>
  </li>`;
}

function render() {
  const list = document.getElementById("list");
  const relevant = DATA.filter(it => it.is_relevant);
  const irrelevant = DATA.filter(it => !it.is_relevant);

  // 相关项（已按相关度+热度排序）逐条渲染，带复选框
  let html = relevant.map(it => itemRow(it, true)).join("");

  // 不相关项整区折叠：一条可点击的折叠头 + 默认隐藏的容器（容器内也带复选框，可捞回）
  if (irrelevant.length) {
    html += `<li class="fold-head" id="foldHead" onclick="toggleIrrelevant()">
        <span id="foldIcon">▸</span> 不相关项（${irrelevant.length} 条）· 点击展开
      </li>`;
    html += `<li class="fold-box" id="irrelevantBox">
        <ul class="list" id="irrelevantList" style="width:100%">
          ${irrelevant.map(it => itemRow(it, true)).join("")}
        </ul>
      </li>`;
  }
  list.innerHTML = html;

  document.getElementById("toolbar").style.display = DATA.length ? "flex" : "none";
  document.getElementById("result").style.display = "none";
  updateCount();
}

function toggleIrrelevant() {
  const box = document.getElementById("irrelevantBox");
  const icon = document.getElementById("foldIcon");
  const open = box.style.display === "block";
  box.style.display = open ? "none" : "block";
  icon.textContent = open ? "▸" : "▾";
}

// 相关区复选框（折叠头与折叠容器之前的那些）
function relevantBoxes() {
  return Array.from(document.querySelectorAll('#list > li:not(.fold-head):not(.fold-box) input[type=checkbox]'));
}
// 全部已勾选项（含折叠区，用于确定生成）
function allCheckedBoxes() {
  return Array.from(document.querySelectorAll('#list input[type=checkbox]:checked'));
}
function updateCount() {
  const rel = relevantBoxes();
  const chosen = rel.filter(c => c.checked).length;
  document.getElementById("countBadge").textContent =
    `相关 ${rel.length} 条（已选 ${chosen}）· 不相关 ${DATA.filter(it => !it.is_relevant).length} 条`;
}
// 全选/全不选只作用于相关区；折叠区需展开手动勾
function selectAll(on) {
  relevantBoxes().forEach(c => c.checked = on);
  updateCount();
}

function confirmPick() {
  const ids = new Set(allCheckedBoxes().map(c => Number(c.value)));
  PICKED = DATA.filter(it => ids.has(it.id));
  document.getElementById("pickCount").textContent = PICKED.length;
  document.getElementById("picked").innerHTML =
    PICKED.length ? PICKED.map(it => itemRow(it, false)).join("")
                  : '<div class="empty">未选中任何热点。</div>';
  document.getElementById("result").style.display = "block";
  document.getElementById("briefResult").style.display = "none";  // 新选择后清旧快讯
  document.getElementById("briefStatus").textContent = "";
  document.getElementById("longformResult").style.display = "none";  // 新选择后清旧长文
  document.getElementById("longformStatus").textContent = "";
  document.getElementById("result").scrollIntoView({behavior: "smooth", block: "start"});
}

// 极简 Markdown → HTML：仅支持快讯用到的 ## 标题、**加粗**、自然段。先转义防 XSS。
function renderMarkdown(md) {
  const lines = (md || "").split(/\r?\n/);
  let html = "", para = [];
  const flush = () => {
    if (para.length) {
      let t = esc(para.join(" ")).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
      html += `<p>${t}</p>`;
      para = [];
    }
  };
  for (const line of lines) {
    const m = line.match(/^#{1,6}\s+(.*)$/);
    if (m) {
      flush();
      let t = esc(m[1]).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
      html += `<h3 class="brief-title">${t}</h3>`;
    } else if (line.trim() === "") {
      flush();
    } else {
      para.push(line.trim());
    }
  }
  flush();
  return html;
}

async function writeBrief() {
  if (!PICKED.length) return;
  const btn = document.getElementById("btnBrief");
  const st = document.getElementById("briefStatus");
  const errbox = document.getElementById("errbox");
  btn.disabled = true;
  errbox.innerHTML = "";
  st.innerHTML = '<span class="spinner"></span> 正在撰写快讯…';
  try {
    const resp = await fetch("/api/brief", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({items: PICKED}),
    });
    const data = await resp.json();
    if (data.error) throw new Error(data.error);
    const briefs = data.briefs || [];
    document.getElementById("briefCount").textContent = briefs.length;
    document.getElementById("briefs").innerHTML = briefs.map(b => {
      const srcLine = `<div class="brief-src">来源：${esc(b.source)}` +
        (b.url ? ` · <a href="${esc(b.url)}" target="_blank" rel="noopener">原文链接</a>` : "") + `</div>`;
      const body = b.error
        ? `<div class="errbox">生成失败：${esc(b.error)}</div>`
        : `<div class="brief-body">${renderMarkdown(b.brief)}</div>`;
      return `<div class="brief-card">${body}${srcLine}</div>`;
    }).join("");
    document.getElementById("briefResult").style.display = "block";
    st.textContent = `已生成 ${briefs.length} 篇`;
    document.getElementById("briefResult").scrollIntoView({behavior: "smooth", block: "start"});
  } catch (e) {
    st.textContent = "撰写失败。";
    errbox.innerHTML = "<b>出错：</b>" + esc(e.message);
  } finally {
    btn.disabled = false;
  }
}

async function writeLongform() {
  if (!PICKED.length) return;
  const btn = document.getElementById("btnLongform");
  const st = document.getElementById("longformStatus");
  const errbox = document.getElementById("errbox");
  btn.disabled = true;
  errbox.innerHTML = "";
  st.innerHTML = '<span class="spinner"></span> 正在撰写长文（约 1~2 分钟）…';
  try {
    const resp = await fetch("/api/longform", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({items: PICKED}),
    });
    const data = await resp.json();
    if (data.error) throw new Error(data.error);
    const srcList = (data.sources || []).map(s =>
      `<li>${esc(s.source)}：${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>` : esc(s.title)}</li>`
    ).join("");
    document.getElementById("longform").innerHTML =
      `<div class="longform-card">${renderMarkdown(data.article)}</div>` +
      (srcList ? `<div class="brief-src">素材来源：<ul>${srcList}</ul></div>` : "");
    document.getElementById("longformResult").style.display = "block";
    st.textContent = "已生成";
    document.getElementById("longformResult").scrollIntoView({behavior: "smooth", block: "start"});
  } catch (e) {
    st.textContent = "撰写失败。";
    errbox.innerHTML = "<b>出错：</b>" + esc(e.message);
  } finally {
    btn.disabled = false;
  }
}

async function crawl() {
  const btn = document.getElementById("btnCrawl");
  const status = document.getElementById("status");
  const errbox = document.getElementById("errbox");
  btn.disabled = true;
  errbox.innerHTML = "";
  status.innerHTML = '<span class="spinner"></span> 正在抓取，请稍候…';
  try {
    const resp = await fetch("/api/crawl", {method: "POST"});
    const data = await resp.json();
    if (data.error) throw new Error(data.error);
    DATA = data.items || [];
    render();
    status.textContent = `抓取完成：共 ${data.total} 条（${data.fetched_at}）`;
    if (data.errors && Object.keys(data.errors).length) {
      errbox.innerHTML = "<b>部分来源抓取异常：</b><br>" +
        Object.entries(data.errors).map(([k,v]) => `${esc(k)}：${esc(v)}`).join("<br>");
    }
  } catch (e) {
    status.textContent = "抓取失败。";
    errbox.innerHTML = "<b>出错：</b>" + esc(e.message);
  } finally {
    btn.disabled = false;
  }
}
</script>
</body>
</html>"""


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
