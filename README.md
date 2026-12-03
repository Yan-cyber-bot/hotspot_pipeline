# 热点抓取

按 `要求.txt` 抓取 4 个平台热搜 + 17 个行业公众号文章，输出 JSON 与 Markdown 报告。

## 抓取范围

| 来源 | 条数 | 数据源 |
|------|------|--------|
| 微博 | 50 | `v2.xxapi.cn` 热搜聚合（官方接口需登录） |
| 知乎 | 30 | `api.zhihu.com` 移动端热榜（免登录） |
| 百度 | 50 | `top.baidu.com` 官方实时榜 |
| 抖音 | 50 | `iesdouyin.com` 官方热搜榜 |
| 公众号行业媒体 | 95（预览 10） | 各账号 RSS 源（见下） |

## 安装与运行

```bash
pip install -r requirements.txt
python fetch.py
```

输出在 `output/`：每平台一份 JSON（`weibo.json` 等）、`wechat.json`、
以及汇总报告 `report_<时间戳>.md`。四个热搜平台开箱即用，无需配置。

> Windows 终端若显示中文乱码，是控制台编码（GBK）问题，不影响写入文件；
> 文件本身为 UTF-8，可用编辑器或 `type`（配合 `chcp 65001`）正常查看。

## 配置公众号 RSS

微信官方无公开的文章列表接口，公共 RSSHub 的 wechat 路由已被封/弃用，
因此公众号部分需你自备 RSS 源（自建 [RSSHub](https://docs.rsshub.app/)、
[wechat2rss](https://wechat2rss.xlab.app/) 或购买的源均可）。

编辑 `feeds.json`，为每个账号填入对应 RSS 地址：

```json
{
  "新榜": "https://你的源/wechat/xinbang",
  "澎湃新闻": "https://你的源/wechat/thepaper"
}
```

留空的账号会被自动跳过并在运行时告警。支持 RSS 2.0 与 Atom 两种格式，
抓取后按发布时间倒序合并，总量截断到 95 条，报告中预览前 10 条。

## 自定义

所有参数集中在 `config.py`：平台条数、公众号名单、目标总数、预览条数、
超时与重试次数。改这里即可，无需动抓取逻辑。

## 结构

```
config.py            参数配置
feeds.json           公众号 → RSS 源映射（需填写）
fetch.py             入口：调度 + 输出
sources/
  http_util.py       带重试的 HTTP 封装
  hotsearch.py       微博/知乎/百度/抖音 抓取
  wechat.py          公众号 RSS 抓取与解析
output/              运行生成（JSON + 报告）
```
