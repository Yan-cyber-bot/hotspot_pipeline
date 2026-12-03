# -*- coding: utf-8 -*-
"""热点抓取配置。参数来自 要求.txt，集中在此便于修改。"""

# 四个热搜平台与各自抓取条数
PLATFORMS = {
    "weibo":  {"name": "微博", "limit": 50},
    "zhihu":  {"name": "知乎", "limit": 30},
    "baidu":  {"name": "百度", "limit": 50},
    "douyin": {"name": "抖音", "limit": 50},
}

# 17 个行业公众号（顺序即需求中给出的顺序）
WECHAT_ACCOUNTS = [
    "新腕儿", "短剧自习室", "新榜", "完美世界", "绘梦工坊AI", "漫剧有数",
    "wuhu动画", "澎湃新闻", "红星新闻", "每日经济新闻", "创意最前线", "帧探影视",
    "小声比比", "傅盛", "凤凰WEEKLY", "火山引擎", "快手",
]

WECHAT_TOTAL = 95      # 公众号文章目标总条数
WECHAT_PREVIEW = 10    # Markdown 报告中公众号预览条数

# 网络请求
REQUEST_TIMEOUT = 15   # 单次请求超时（秒）
REQUEST_RETRIES = 2    # 失败重试次数
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

OUTPUT_DIR = "output"
FEEDS_FILE = "feeds.json"

# ---- 相关度筛选 ----
# 相关度判据关键词：命中这些主题的热点视为相关
RELEVANCE_KEYWORDS = [
    "AI漫剧", "AI短剧", "AI真人剧", "AI影视", "AI电影",
    "肖像授权", "人脸授权", "声音授权", "AI演员", "AI选角",
    "数字形象", "数字分身", "AI模型", "视频生成", "AI侵权",
    "AI盗脸", "红果短剧", "短剧出海", "互动影游", "平台扶持",
    "IP改编", "AI内容商业化",
]
IRRELEVANT_RATIO = 0.20     # 排序后判为「不相关」的尾部占比（零分优先，不足则补足到此比例）
TFIDF_NGRAM = (2, 3)        # TF-IDF 字符级 n-gram 范围（char_wb），绕开中文分词
SCORE_FLOOR = 5             # 相似度×100 低于此值视为零分/不相关

# ---- 撰写快讯（DeepSeek API，OpenAI 兼容）----
# API key 不入库，运行时从环境变量 DEEPSEEK_API_KEY 读取
DEEPSEEK_BASE_URL = "https://api.deepseek.com/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"
DEEPSEEK_TIMEOUT = 60             # 快讯生成超时（秒）
DEEPSEEK_LONGFORM_TIMEOUT = 120   # 长文更长更慢，单独给足超时（秒）
