# -*- coding: utf-8 -*-
"""共享的 HTTP 请求封装：统一 UA、超时、重试。"""

import time

import requests

import config


def get(url, *, params=None, expect="json"):
    """带重试的 GET。

    返回 (data, error)：
      - 成功时 data 为解析后的 json（expect="json"）或原始文本（expect="text"），error 为 None
      - 失败时 data 为 None，error 为错误字符串
    """
    headers = {"User-Agent": config.USER_AGENT}
    last_err = None
    for attempt in range(config.REQUEST_RETRIES + 1):
        try:
            resp = requests.get(
                url, params=params, headers=headers,
                timeout=config.REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            if expect == "json":
                return resp.json(), None
            return resp.text, None
        except Exception as exc:  # 网络/解析异常都归一化
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < config.REQUEST_RETRIES:
                time.sleep(1.5 * (attempt + 1))
    return None, last_err
