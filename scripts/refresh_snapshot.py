"""生成 Vercel 部署用的数据快照

用法：
    python scripts/refresh_snapshot.py                # 抓取真实数据并更新快照（CI 用）
    python scripts/refresh_snapshot.py --no-fetch     # 不抓取，仅整理既有快照
    python scripts/refresh_snapshot.py --from-local    # 从本地开发库导出为初始快照

产物：
    api/data/items.json   条目数组（Store 直接读取）
    api/data/meta.json    生成时间、总数、来源分布
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPSHOT_DIR = os.path.join(ROOT, "api", "data")
SNAPSHOT_FILE = os.path.join(SNAPSHOT_DIR, "items.json")
META_FILE = os.path.join(SNAPSHOT_DIR, "meta.json")
LOCAL_FILE = os.path.join(ROOT, "backend", "app", "data", "items.json")


def parse_args():
    p = argparse.ArgumentParser(description="刷新电力热数据快照")
    p.add_argument("--from-local", action="store_true", help="从本地开发库 backend/app/data 导出")
    p.add_argument("--no-fetch", action="store_true", help="跳过抓取，仅整理既有数据")
    p.add_argument("--keep-days", type=int, default=45, help="快照保留最近多少天的条目")
    p.add_argument("--keep-placeholder", action="store_true",
                   help="保留 URL 仅到域名首页的占位条目（默认剔除）")
    return p.parse_args()


def to_dt(iso: str):
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        return None


def _is_placeholder(url: str) -> bool:
    """URL 只有域名、没有具体路径 → 视为占位/种子条目"""
    try:
        path = urlparse(url).path.strip("/")
    except Exception:
        return True
    return len(path) == 0


def main() -> int:
    args = parse_args()

    source = LOCAL_FILE if args.from_local else SNAPSHOT_FILE
    if not os.path.exists(source):
        print(f"[warn] 数据源不存在：{source}")

    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    # 在 import app.* 之前设定环境，Store 才能在正确路径加载
    os.environ["ELEC_HOT_DATA_FILE"] = source
    os.environ["ELEC_HOT_DATA_DIR"] = os.path.dirname(source)
    os.environ["ELEC_HOT_NO_SCHEDULER"] = "1"
    os.environ["ELEC_HOT_READ_ONLY"] = "1"  # 由脚本自己写快照，禁用 Store 自动落盘

    sys.path.insert(0, os.path.join(ROOT, "backend"))
    from app.fetchers.base import BJT  # noqa: E402
    from app.fetchers.runner import enrich, fetch_all  # noqa: E402
    from app.store import Store  # noqa: E402

    store = Store()
    before = len(store.all())
    print(f"[info] 载入既有条目：{before} 条（来源 {os.path.relpath(source, ROOT)}）")

    new_items = []
    if not args.no_fetch:
        print("[info] 开始抓取真实源（Playwright）…")
        new_items = fetch_all(store)
        print(f"[info] 抓取完成，新增 {len(new_items)} 条")

    cutoff = datetime.now(BJT) - timedelta(days=args.keep_days)
    kept = []
    dropped = 0
    placeholder = 0
    for it in store.all():
        dt = to_dt(it.published_at)
        if dt is not None and dt.tzinfo is None:
            dt = dt.replace(tzinfo=BJT)
        if dt is not None and dt < cutoff:
            dropped += 1
            continue
        # 剔除占位条目：URL 只有域名没有路径，点进去拿不到正文
        if not args.keep_placeholder and _is_placeholder(it.url):
            placeholder += 1
            continue
        enrich(it)
        kept.append(it.to_dict())

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=2)

    source_counts = Counter(item["source"] for item in kept)
    category_counts = Counter(item["category"] for item in kept)
    meta = {
        "generated_at": datetime.now(BJT).isoformat(timespec="seconds"),
        "total": len(kept),
        "new_items": len(new_items),
        "keep_days": args.keep_days,
        "dropped_expired": dropped,
        "dropped_placeholder": placeholder,
        "sources": dict(source_counts.most_common()),
        "categories": dict(category_counts.most_common()),
    }
    with open(META_FILE, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"[ok] 快照已写出：{len(kept)} 条"
          f"（丢弃过期 {dropped} 条、占位 {placeholder} 条）")
    print(f"[ok] 来源分布：{dict(source_counts)}")
    print(f"[ok] 文件：{os.path.relpath(SNAPSHOT_FILE, ROOT)}、{os.path.relpath(META_FILE, ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
