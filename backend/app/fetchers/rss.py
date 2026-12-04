"""RSS 源抓取器"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List

import feedparser

from ..models import Item
from .base import BaseFetcher, make_id, to_iso, parse_heat, now_iso


def _clean_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


class RSSFetcher(BaseFetcher):
    def __init__(self, name: str, url: str, source: str, category: str, tags: list = None):
        self.name = name
        self.url = url
        self.source = source
        self.category = category
        self.tags = tags or []

    def fetch(self) -> List[Item]:
        items: List[Item] = []
        try:
            feed = feedparser.parse(self.url)
        except Exception:
            return items
        for e in feed.entries[:40]:
            title = getattr(e, "title", "").strip()
            link = getattr(e, "link", "").strip()
            summary = getattr(e, "summary", getattr(e, "description", "")).strip()
            summary = _clean_html(summary)[:300]
            if not title or not link:
                continue
            published = e.get("published_parsed") or e.get("updated_parsed")
            if published:
                try:
                    dt = datetime(*published[:6])
                    published_iso = to_iso(dt)
                except Exception:
                    published_iso = to_iso(datetime.now())
            else:
                published_iso = to_iso(datetime.now())
            items.append(Item(
                id=make_id(link, title),
                title=title,
                summary=summary,
                url=link,
                source=self.source,
                category=self.category,
                published_at=published_iso,
                fetched_at=now_iso(),
                heat=parse_heat(title + summary, _parse_dt(published_iso)),
                tags=self.tags,
            ))
        return items


def _parse_dt(iso: str) -> datetime:
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        return datetime.now()
