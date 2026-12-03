# 项目：热点抓取

按 `要求.txt` 从 4 个平台抓热搜 + 17 个行业公众号抓文章，输出 JSON 与 Markdown 报告。
纯 Python + requests，无浏览器依赖。入口：`python fetch.py`。

## 当前进度（2026-12-02）

五个来源全部实现并实跑验证通过。公众号部分改为「按媒体名做新闻检索」方案。

| 来源 | 目标条数 | 状态 | 数据源 |
|------|------|------|--------|
| 微博 | 50 | ✅ 实跑 50/50 | `https://v2.xxapi.cn/api/weibohot`（`data[]`: title/hot/url/index） |
| 知乎 | 30 | ✅ 实跑 30/30 | `https://api.zhihu.com/topstory/hot-lists/total?limit=50`（免登录，`data[].target`: title/url，`detail_text` 为热度） |
| 百度 | 50 | ✅ 实跑 50/50 | `https://top.baidu.com/api/board?platform=wise&tab=realtime`（列表在 `data.cards[*].content[*].content`，字段 `word`/`url`；**无热度字段**） |
| 抖音 | 50 | ✅ 实跑 50/50 | `https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/`（`word_list[]`: word/hot_value；无直达链接，构造搜索链接） |
| 公众号行业媒体 | 95（预览 10） | ✅ 实跑 80/95（16/17 号命中） | 新闻检索：Google 新闻 RSS 为主 + 百度新闻 HTML 兜底，每号最多 5 条 |

## 关键决策与踩坑

- 原计划用 `60s.viki.moe` 取微博/知乎，**实跑 429 限流 + 超时**，已换成上表的直连源（xxapi / 官方 zhihu 移动端）。微博/知乎官方接口需登录 cookie（403/401），故不直连。
- **公众号原文是硬限制**：微信官方无公开文章列表接口；公共 RSSHub 的 wechat 路由实测 503/弃用，自配 RSS（wechat2rss）需搭服务/买源，用户未采用。`微信公众号接口整理.md` 只是公众号开发者接口（管自己的号、发消息/建菜单），**解决不了「读别人号的文章列表」**。
- **最终方案：按媒体名做新闻检索（有损折中）**。拿到的是「提到该媒体名的新闻」，**不一定是该号自己发的推文**。相关度看名字独特性：独特名（短剧自习室/新腕儿/绘梦工坊AI）相关度高；大公司名（快手/完美世界）混入公司新闻；撞词名（新榜→超算榜、创意最前线→日本"创意前线"）有噪声。`sources/wechat.py` 的 `fetch_wechat()` 保留原返回结构，`fetch.py`/报告渲染未改。
- **双后端踩坑**：
  - **百度新闻 HTML**（`news.baidu.com/ns?word=...&tn=news&rn=20`）：必须带完整浏览器头（`Accept-Language`+`Referer`），否则返回「百度安全验证」页。**批量检索 3~4 个号后整个 IP 进风控**，持续返回空壳页（~2.6KB），冷却 20s 不够。单独手测能成、批量必封，故仅作兜底。
  - **Google 新闻 RSS**（`news.google.com/rss/search?q=...&hl=zh-CN&gl=CN&ceid=CN:zh-Hans`）：质量好、不封 IP、自带 pubDate，是主力。**但大陆网络常不可达（超时），需用户网络能连 Google**。实跑 16/17 号全走 Google 命中、0 封禁。`link` 是 Google 跳转链（非原文直链）。
  - 降级逻辑在 `_search()`：先 Google 后百度，哪个先有结果用哪个；两者都失败才跳过告警。
  - `feeds.json` 现方案**已不使用**（旧 RSS 自配方案的残留）。
- Windows 终端中文乱码仅为控制台 GBK 编码显示问题，写入文件均为正确 UTF-8；脚本运行加 `-X utf8` 可避免 print 乱码。

## 结构

```
config.py            参数（平台条数/公众号名单/WECHAT_TOTAL=95/WECHAT_PREVIEW=10/超时重试）
feeds.json           17 个公众号 → RSS 源映射（_ 开头键为说明，忽略）
fetch.py             CLI 入口：调度所有源 → 写 output/（JSON + report_<时间戳>.md）；全失败才退出码非 0
app.py               网页可视化（Flask）：python app.py → http://127.0.0.1:5000。
                     POST /api/crawl 实时跑全部源、落 output/、返回合并扁平列表
                     {id,source,title,url,hot,extra}。单页内联 HTML/CSS/JS，无外部依赖：
                     爬取按钮 / 每条复选框 / 全选 / 全不选 / 确定生成选中列表。
sources/http_util.py get()：带 UA/超时/重试，异常归一化为 (data, error)
sources/hotsearch.py fetch_weibo/zhihu/baidu/douyin + FETCHERS 字典；统一返回结构 _result()
sources/wechat.py    fetch_wechat()：按媒体名检索新闻（Google RSS 主 + 百度 HTML 兜底），每号≤5 条
output/              运行生成
```

## 待办

- 用户提供 `feeds.json` 的 RSS 源地址后，验证公众号抓取（预期按时间排序、报告预览 10 条、标注总数）。
- 可选：帮用户搭本地 RSSHub / wechat2rss 产出这些 RSS 源。
