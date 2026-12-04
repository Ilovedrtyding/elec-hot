"""内存存储 + JSON 持久化"""
from __future__ import annotations

import json
import os
import threading
from typing import List, Optional

from .models import Item

# 数据目录可通过环境变量覆盖（Serverless 环境指向打包进函数的只读快照）
DATA_DIR = os.environ.get("ELEC_HOT_DATA_DIR") or os.path.join(os.path.dirname(__file__), "data")
ITEMS_FILE = os.environ.get("ELEC_HOT_DATA_FILE") or os.path.join(DATA_DIR, "items.json")
# 只读模式：Serverless 文件系统不可写，跳过持久化
READ_ONLY = os.environ.get("ELEC_HOT_READ_ONLY") == "1"


class Store:
    def __init__(self):
        if not READ_ONLY:
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
            except OSError:
                pass
        self._lock = threading.Lock()
        self._items: dict[str, Item] = {}
        self._load()

    def _load(self):
        if os.path.exists(ITEMS_FILE):
            try:
                with open(ITEMS_FILE, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                for d in raw:
                    # 兼容旧数据：补齐新增字段
                    d.setdefault("score", 0)
                    d.setdefault("recommend", "")
                    it = Item(**d)
                    self._items[it.id] = it
            except Exception:
                self._items = {}

    def _save(self):
        if READ_ONLY:
            return
        try:
            with open(ITEMS_FILE, "w", encoding="utf-8") as f:
                json.dump([it.to_dict() for it in self._items.values()],
                          f, ensure_ascii=False, indent=2)
        except OSError:
            # 只读文件系统（如 Vercel）静默降级为纯内存存储
            pass

    def upsert(self, item: Item):
        with self._lock:
            self._items[item.id] = item
            self._save()

    def upsert_many(self, items: List[Item]):
        with self._lock:
            for it in items:
                self._items[it.id] = it
            self._save()

    def all(self) -> List[Item]:
        with self._lock:
            return sorted(self._items.values(), key=lambda x: x.published_at, reverse=True)

    def get(self, item_id: str) -> Optional[Item]:
        with self._lock:
            return self._items.get(item_id)
