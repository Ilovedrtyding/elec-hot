"""数据模型定义：电力行业资讯条目"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class Item:
    """单条电力资讯/政策动态"""
    id: str
    title: str
    summary: str
    url: str
    source: str          # 来源：国家能源局 / 国家电网 / 南方电网 / 发改委 等
    category: str        # 分类：政策 / 电网 / 新能源 / 市场 / 行业 / 技术
    published_at: str    # ISO 时间字符串
    fetched_at: str      # 抓取时间
    heat: int = 0        # 热度值
    tags: list = field(default_factory=list)
    score: int = 0       # AI 评分（0-100）
    recommend: str = ""  # 推荐理由

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class HotEvent:
    """热点事件聚合"""
    id: str
    title: str
    summary: str
    category: str
    heat: int
    item_count: int
    first_seen: str
    latest_at: str

    def to_dict(self) -> dict:
        return asdict(self)
