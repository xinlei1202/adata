# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数
"""

import threading
import time
from collections import defaultdict
from urllib.parse import urlparse

import requests


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class RateLimiter:
    """
    频率限制器：按域名控制请求频率
    默认每分钟30次请求
    """
    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init()
        return cls._instance

    def _init(self):
        self._domain_limits = {}  # 域名 -> 每分钟最大请求数
        self._domain_requests = defaultdict(list)  # 域名 -> 请求时间戳列表
        self._lock = threading.Lock()
        self._default_limit = 30  # 默认每分钟30次

    def set_limit(self, domain: str, limit: int):
        """
        设置指定域名的频率限制
        :param domain: 域名，如 'api.example.com'
        :param limit: 每分钟最大请求数
        """
        with self._lock:
            self._domain_limits[domain] = limit

    def set_default_limit(self, limit: int):
        """
        设置默认的频率限制
        :param limit: 每分钟最大请求数
        """
        with self._lock:
            self._default_limit = limit

    def _get_domain(self, url: str) -> str:
        """从URL中提取域名"""
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return url

    def wait_if_needed(self, url: str):
        """
        检查并等待，确保请求频率不超过限制
        :param url: 请求的URL
        """
        domain = self._get_domain(url)
        limit = self._domain_limits.get(domain, self._default_limit)

        with self._lock:
            now = time.time()
            window_start = now - 60  # 60秒窗口

            # 清理窗口外的请求记录
            requests_in_window = [t for t in self._domain_requests[domain] if t > window_start]
            self._domain_requests[domain] = requests_in_window

            # 如果当前窗口内请求数已达上限，等待
            if len(requests_in_window) >= limit:
                oldest_request = min(requests_in_window)
                sleep_time = 60 - (now - oldest_request)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                    now = time.time()

            # 记录本次请求时间
            self._domain_requests[domain].append(now)


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None) -> None:
        super().__init__()
        self.sun_proxy = sun_proxy
        self._rate_limiter = RateLimiter()

    def set_rate_limit(self, domain: str, limit: int):
        """
        设置指定域名的请求频率限制
        :param domain: 域名，如 'api.example.com'
        :param limit: 每分钟最大请求数
        """
        self._rate_limiter.set_limit(domain, limit)

    def set_default_rate_limit(self, limit: int):
        """
        设置默认的请求频率限制
        :param limit: 每分钟最大请求数
        """
        self._rate_limiter.set_default_limit(limit)

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 1. 频率限制检查
        if url:
            self._rate_limiter.wait_if_needed(url)
        # 2. 获取设置代理
        proxies = self.__get_proxies(proxies)
        # 3. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


sun_requests = SunRequests()
