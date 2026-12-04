"""抓取器基类与工具函数"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import requests

from ..models import Item

HEADERS = {
    "User-Agent": "elec-hot/1.0 (+https://github.com/elec-hot)",
    "Accept-Encoding": "gzip, deflate",
}

# 北京时间时区
BJT = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(BJT).isoformat()


def make_id(url: str, title: str) -> str:
    raw = f"{url}|{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def to_iso(dt) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BJT)
    return dt.astimezone(BJT).isoformat()


def parse_heat(text: Optional[str], published_dt: datetime) -> int:
    """基于标题关键词 + 时间衰减计算热度"""
    base = 0
    kw_weights = {
        "通知": 30, "政策": 30, "意见": 30, "办法": 25, "规划": 35,
        "印发": 25, "发布": 20, "改革": 25, "电价": 25, "电价改革": 35,
        "新能源": 20, "储能": 25, "碳中和": 30, "碳达峰": 30, "绿电": 20,
        "现货": 30, "市场": 15, "特高压": 20, "电网": 15, "招标": 15,
        "首": 20, "首个": 25, "试点": 20, "核准": 20,
    }
    if text:
        for kw, w in kw_weights.items():
            if kw in text:
                base += w
    # 时间衰减：越新热度越高
    try:
        if published_dt.tzinfo is None:
            published_dt = published_dt.replace(tzinfo=BJT)
        age_hours = max(0, (datetime.now(BJT) - published_dt.astimezone(BJT)).total_seconds() / 3600)
    except Exception:
        age_hours = 24
    decay = max(0, 1 - age_hours / 72)
    base = int(base * (0.4 + 0.6 * decay))
    return base


class BaseFetcher:
    name = "base"

    def fetch(self) -> List[Item]:
        raise NotImplementedError

    @staticmethod
    def _get(url: str, timeout: int = 15) -> requests.Response:
        return requests.get(url, headers=HEADERS, timeout=timeout)
