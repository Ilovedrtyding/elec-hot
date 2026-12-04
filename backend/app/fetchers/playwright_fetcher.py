"""Playwright 动态渲染抓取器

针对无 RSS、且为 JS 动态渲染的电力政策/新闻网站。
用无头浏览器渲染页面后提取 <a> 链接标题与 URL，从 URL 中解析发布日期。

支持的可配置项：
- url: 列表页地址
- domain_filter: 仅保留含该关键字的链接（可选）
- title_min_len: 标题最短长度
- title_blacklist: 标题黑名单
- url_date_pattern: 从 URL 提取日期的正则（如国家能源局 /20261127/xxx）
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional

from ..models import Item
from .base import BaseFetcher, make_id, to_iso, parse_heat, now_iso, BJT


class PlaywrightFetcher(BaseFetcher):
    def __init__(
        self,
        name: str,
        url: str,
        source: str,
        category: str,
        tags: list = None,
        domain_filter: Optional[str] = None,
        title_min_len: int = 8,
        title_blacklist: tuple = (),
        title_keywords: tuple = None,
        url_date_pattern: Optional[str] = None,
        max_items: int = 20,
    ):
        self.name = name
        self.url = url
        self.source = source
        self.category = category
        self.tags = tags or []
        self.domain_filter = domain_filter
        self.title_min_len = title_min_len
        self.title_blacklist = title_blacklist
        self.title_keywords = title_keywords
        self.url_date_pattern = url_date_pattern
        self.max_items = max_items

    def fetch(self) -> List[Item]:
        items: List[Item] = []
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return items

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                try:
                    page.goto(self.url, timeout=30000, wait_until="domcontentloaded")
                    page.wait_for_timeout(4000)
                    links = page.eval_on_selector_all(
                        "a", "els => els.map(e => ({t: e.innerText.trim(), h: e.href}))"
                    )
                finally:
                    browser.close()
        except Exception:
            return items

        seen = set()
        for it in links:
            title = re.sub(r"\s+", " ", it["t"]).strip()
            href = it["h"]
            if len(title) < self.title_min_len:
                continue
            if not href.startswith("http"):
                continue
            if self.domain_filter and self.domain_filter not in href:
                continue
            if any(b in title for b in self.title_blacklist):
                continue
            if self.title_keywords and not any(k in title for k in self.title_keywords):
                continue
            if title in seen:
                continue
            seen.add(title)

            published_dt = self._extract_date(href)
            items.append(Item(
                id=make_id(href, title),
                title=title,
                summary="",
                url=href,
                source=self.source,
                category=self.category,
                published_at=to_iso(published_dt),
                fetched_at=now_iso(),
                heat=parse_heat(title, published_dt),
                tags=self.tags,
            ))
            if len(items) >= self.max_items:
                break
        return items

    def _extract_date(self, url: str) -> datetime:
        """从 URL 提取日期；提取不到则用当前时间"""
        if self.url_date_pattern:
            m = re.search(self.url_date_pattern, url)
            if m:
                try:
                    y, mo, d = m.group(1), m.group(2), m.group(3)
                    return datetime(int(y), int(mo), int(d), 12, 0, 0)
                except Exception:
                    pass
        return datetime.now(BJT)
