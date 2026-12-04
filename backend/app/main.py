"""电力热（Elec-Hot）后端 API"""
from __future__ import annotations

import os
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .fetchers.runner import seed_if_empty, fetch_all, fetch_article_content
from .models import Item, HotEvent
from .store import Store
from .fetchers.base import BJT, now_iso

# Serverless 环境（Vercel）标志：无持久化、无后台调度、无浏览器抓取
SERVERLESS = os.environ.get("ELEC_HOT_SERVERLESS") == "1"
SCRAPING_ENABLED = os.environ.get("ELEC_HOT_NO_SCHEDULER") != "1"

app = FastAPI(title="电力热 Elec-Hot", version="1.1.0", description="电力行业最新政策与动态资讯站")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = Store()
seed_if_empty(store)

CATEGORIES = ["政策", "电网", "新能源", "市场", "行业", "技术"]
WINDOWS = {"24h": 24, "7d": 168, "30d": 720}

# 最近一次抓取时间（线上从快照的 meta.json 读取）
def _load_refresh_meta() -> dict:
    import json
    from .store import ITEMS_FILE
    try:
        path = os.path.join(os.path.dirname(ITEMS_FILE), "meta.json")
        with open(path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        return {"at": meta.get("generated_at") or now_iso(),
                "new": int(meta.get("new_items") or 0)}
    except Exception:
        return {"at": now_iso(), "new": 0}


LAST_REFRESH = _load_refresh_meta()


def _now() -> datetime:
    return datetime.now(BJT)


def _window_hours(window: str) -> int:
    return WINDOWS.get(window, 24)


def _filter(items: List[Item], category: str = None, keyword: str = None,
            window_hours: int = None, source: str = None) -> List[Item]:
    result = items
    if category:
        result = [i for i in result if i.category == category]
    if source:
        result = [i for i in result if i.source == source]
    if keyword:
        kw = keyword.lower()
        result = [i for i in result if kw in i.title.lower() or kw in i.summary.lower()
                  or any(kw in t.lower() for t in i.tags)]
    if window_hours:
        cutoff = _now() - timedelta(hours=window_hours)
        result = [i for i in result if _parse_dt(i.published_at) >= cutoff]
    return result


def _parse_dt(iso: str) -> datetime:
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        return _now()


@app.get("/api/v1/latest")
def latest(
    window: str = Query("24h", description="24h / 7d / 30d"),
    category: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    mode: str = Query("featured", description="featured 或 all"),
):
    items = store.all()
    hours = _window_hours(window)
    items = _filter(items, category=category, window_hours=hours)
    total = len(items)
    if mode == "featured":
        items = sorted(items, key=lambda x: x.heat, reverse=True)
    return {"items": [i.to_dict() for i in items[offset:offset + limit]], "total": total,
            "has_more": offset + limit < total}


@app.get("/api/v1/search")
def search(q: str = Query(..., min_length=1), window: str = Query("7d"),
           limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    items = store.all()
    hours = _window_hours(window)
    items = _filter(items, keyword=q, window_hours=hours)
    items = sorted(items, key=lambda x: x.heat, reverse=True)
    total = len(items)
    return {"items": [i.to_dict() for i in items[offset:offset + limit]], "total": total,
            "has_more": offset + limit < total}


@app.get("/api/v1/hot")
def hot(limit: int = Query(10, ge=1, le=50)):
    """热点事件聚合：按标题关键词聚类"""
    items = store.all()
    cutoff = _now() - timedelta(hours=72)
    recent = [i for i in items if _parse_dt(i.published_at) >= cutoff]
    # 简单聚类：按标题前几个关键词分组
    groups = defaultdict(list)
    for i in recent:
        key = _topic_key(i.title)
        groups[key].append(i)
    events: List[HotEvent] = []
    for key, g in groups.items():
        g_sorted = sorted(g, key=lambda x: x.published_at, reverse=True)
        latest_item = g_sorted[0]
        events.append(HotEvent(
            id=key,
            title=latest_item.title,
            summary=latest_item.summary,
            category=latest_item.category,
            heat=sum(x.heat for x in g),
            item_count=len(g),
            first_seen=min(x.published_at for x in g),
            latest_at=latest_item.published_at,
        ))
    events.sort(key=lambda x: x.heat, reverse=True)
    return {"events": [e.to_dict() for e in events[:limit]]}


@app.get("/api/v1/items/{item_id}")
def get_item(item_id: str):
    it = store.get(item_id)
    if not it:
        return {"error": "not found"}
    return it.to_dict()


@app.get("/api/v1/items/{item_id}/content")
def get_item_content(item_id: str, fetch: bool = Query(False, description="是否实时抓取正文")):
    """获取文章详情：摘要 +（可选）实时抓取正文"""
    it = store.get(item_id)
    if not it:
        return {"error": "not found"}
    content = ""
    if fetch and it.url:
        content = fetch_article_content(it.url)
    return {"item": it.to_dict(), "content": content}


@app.get("/api/v1/daily")
def daily(window: str = Query("7d"), category: Optional[str] = Query(None),
          limit: int = Query(100, ge=1, le=200)):
    """按日期分组的资讯流（仿 AIHOT 排版）"""
    items = store.all()
    hours = _window_hours(window)
    items = _filter(items, category=category, window_hours=hours)
    # 补充评分（存量数据兼容）
    from .fetchers.runner import enrich
    for it in items:
        if not it.score or not it.recommend:
            enrich(it)
    items = sorted(items, key=lambda x: x.published_at, reverse=True)
    # 按天分组
    groups: dict[str, List[dict]] = {}
    for it in items[:limit]:
        day = it.published_at[:10]
        groups.setdefault(day, []).append(it.to_dict())
    days = []
    for day in sorted(groups.keys(), reverse=True):
        days.append({"date": day, "count": len(groups[day]), "items": groups[day]})
    return {"days": days, "total": len(items)}


@app.get("/api/v1/status")
def status():
    """服务状态：数据量、最近抓取时间"""
    items = store.all()
    return {
        "total_items": len(items),
        "last_refresh": LAST_REFRESH,
        "categories": [c for c in CATEGORIES],
        "environment": "serverless" if SERVERLESS else "local",
        "scraping_enabled": SCRAPING_ENABLED and not SERVERLESS,
    }


@app.get("/api/v1/categories")
def categories():
    items = store.all()
    counts = defaultdict(int)
    for i in items:
        counts[i.category] += 1
    return {"categories": [{"name": c, "count": counts.get(c, 0)} for c in CATEGORIES]}


@app.get("/api/v1/sources")
def sources():
    items = store.all()
    counts = defaultdict(int)
    for i in items:
        counts[i.source] += 1
    result = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    return {"sources": [{"name": k, "count": v} for k, v in result]}


@app.get("/api/v1/refresh")
def refresh():
    """手动触发抓取

    线上（Serverless）环境不支持：浏览器内核无法在函数内运行，
    数据由 GitHub Actions 定时抓取并提交快照后重新部署。
    """
    if SERVERLESS:
        return {
            "status": "disabled",
            "new": 0,
            "total": len(store.all()),
            "message": "线上为只读快照模式，抓取由 GitHub Actions 定时任务完成",
        }
    try:
        new = fetch_all(store)
        LAST_REFRESH.update({"at": now_iso(), "new": len(new)})
        return {"status": "ok", "new": len(new), "total": len(store.all())}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def _topic_key(title: str) -> str:
    # 提取核心关键词作为聚类 key（取前 6 个中文字符粒度）
    cleaned = re.sub(r"[《》\[\]（）()\s]", "", title)
    return cleaned[:6]


# 定时抓取调度（每 30 分钟自动刷新一次）
def _scheduled_refresh():
    try:
        new = fetch_all(store)
        LAST_REFRESH.update({"at": now_iso(), "new": len(new)})
    except Exception:
        pass


def start_scheduler():
    """本地开发时的后台定时抓取；Serverless 环境不启动常驻线程"""
    if not SCRAPING_ENABLED or SERVERLESS:
        return None
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
        scheduler.add_job(_scheduled_refresh, "interval", minutes=30, id="elec-hot-refresh")
        scheduler.start()
        return scheduler
    except Exception:
        return None


_scheduler = start_scheduler()


@app.on_event("shutdown")
def shutdown():
    if _scheduler:
        _scheduler.shutdown(wait=False)


# 挂载前端静态文件（本地开发用；线上由 Vercel CDN 直接托管 public/）
# __file__ = .../elec-hot/backend/app/main.py → 上溯三级到 elec-hot/
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _candidate in ("public", "frontend"):
    FRONTEND_DIR = os.path.join(_BASE_DIR, _candidate)
    if os.path.exists(FRONTEND_DIR):
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
        break
