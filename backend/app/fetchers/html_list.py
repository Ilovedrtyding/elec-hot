"""通用 HTML 列表页抓取器

针对无 RSS、但列表页结构相对规整的电力政策网站。
通过正则提取 <a> 链接与标题，可配置标题黑名单、链接前缀、分类映射。

注意：实际部署时应遵守各来源的 robots 协议与使用条款。
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional
from urllib.parse import urljoin

from ..models import Item
from .base import BaseFetcher, make_id, to_iso, parse_heat, now_iso


class HTMLListFetcher(BaseFetcher):
    def __init__(
        self,
        name: str,
        url: str,
        source: str,
        category: str,
        tags: list = None,
        link_regex: str = r'<a[^>]+href="([^"]+)"[^>]*>([^<]{6,80})</a>',
        base_url: Optional[str] = None,
        title_blacklist: tuple = (),
    ):
        self.name = name
        self.url = url
        self.source = source
        self.category = category
        self.tags = tags or []
        self.link_regex = link_regex
        self.base_url = base_url or url
        self.title_blacklist = title_blacklist

    def fetch(self) -> List[Item]:
        items: List[Item] = []
        try:
            resp = self._get(self.url)
            resp.encoding = resp.apparent_encoding or "utf-8"
            html = resp.text
        except Exception:
            return items

        seen_titles = set()
        for m in re.finditer(self.link_regex, html):
            href, title = m.group(1), m.group(2).strip()
            title = re.sub(r"<[^>]+>", "", title).strip()
            title = re.sub(r"\s+", " ", title)
            if not title or len(title) < 6:
                continue
            if any(b in title for b in self.title_blacklist):
                continue
            if title in seen_titles:
                continue
            seen_titles.add(title)
            link = urljoin(self.base_url, href)
            items.append(Item(
                id=make_id(link, title),
                title=title,
                summary="",
                url=link,
                source=self.source,
                category=self.category,
                published_at=to_iso(datetime.now()),
                fetched_at=now_iso(),
                heat=parse_heat(title, datetime.now()),
                tags=self.tags,
            ))
            if len(items) >= 30:
                break
        return items
