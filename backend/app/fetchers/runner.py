"""抓取器调度与种子数据"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from .base import now_iso, to_iso, BJT, make_id, parse_heat
from .sources import ALL_SOURCES
from .scoring import compute_score, make_recommend
from ..models import Item
from ..store import Store


def enrich(item: Item) -> Item:
    """为条目补充评分与推荐理由"""
    if not item.score:
        item.score = compute_score(item.title, item.source, item.published_at)
    if not item.recommend:
        item.recommend = make_recommend(item.title, item.category, item.source, item.summary)
    return item


def fetch_all(store: Store) -> List[Item]:
    """抓取全部源，写入 store，返回新增条数"""
    new_items: List[Item] = []
    for fetcher in ALL_SOURCES:
        try:
            items = fetcher.fetch()
        except Exception:
            items = []
        for it in items:
            if store.get(it.id) is None:
                enrich(it)
                store.upsert(it)
                new_items.append(it)
    return new_items


def fetch_article_content(url: str) -> str:
    """抓取单篇文章正文（用于详情页）。返回纯文本，失败返回空串。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            try:
                page.goto(url, timeout=30000, wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                text = page.eval_on_selector_all(
                    "p", "els => els.map(e => e.innerText.trim()).filter(t => t.length > 20).join('\\n')"
                )
                if not text:
                    text = page.inner_text("body")
            finally:
                browser.close()
        return text[:5000]
    except Exception:
        return ""


def seed_if_empty(store: Store):
    """若 store 为空，写入种子数据，保证站点首次打开即有内容"""
    if store.all():
        return
    now = datetime.now(BJT)
    # (标题, 分类, 来源, 链接, 摘要, 标签)
    seed = [
        ("国家能源局修订印发《供电企业信息公开实施办法》", "政策",
         "国家能源局", "https://www.nea.gov.cn/",
         "为推进供电企业信息公开、提高工作透明度，国家能源局修订《供电企业信息公开实施办法》，自2026年12月1日起施行。",
         ["政策", "信息公开", "监管"]),
        ("国家能源局就《光伏发电利用率统计监测管理办法》公开征求意见", "新能源",
         "国家能源局", "https://www.nea.gov.cn/",
         "进一步规范光伏发电利用率统计监测，将受限电量拆分为系统原因、场站原因、其他原因三类，仅系统原因计入消纳利用率。",
         ["光伏", "利用率", "征求意见"]),
        ("《新型电力系统建设“十五五”规划》正式印发", "政策",
         "国家发改委", "https://www.ndrc.gov.cn/",
         "规划系统部署新型电力系统建设重点任务，加快构建清洁低碳、安全充裕、经济高效的新型能源体系。",
         ["十五五", "新型电力系统", "规划"]),
        ("国家发改委印发《能源保供中长期合同管理办法（试行）》", "政策",
         "国家发改委", "https://www.ndrc.gov.cn/",
         "规范能源保供中长期合同管理，强化电力、煤炭等能源保供合同的签订与履约监管。",
         ["保供", "中长期合同", "管理办法"]),
        ("国家发改委：加强新型电网、算力网等规划建设，深入整治内卷式竞争", "电网",
         "国家发改委", "https://www.ndrc.gov.cn/",
         "提出加强新型电网、算力网等新型基础设施建设，推动能源电力行业高质量发展。",
         ["新型电网", "算力网", "规划"]),
        ("新央企成立，国家电网、南方电网出资", "行业",
         "北极星电力网", "https://news.bjx.com.cn/",
         "国家电网、南方电网共同出资设立新央企，聚焦电力行业关键领域，进一步优化国有资本布局。",
         ["央企", "国家电网", "南方电网"]),
        ("全国规模最大光氢储一体化项目全面建成", "新能源",
         "北极星电力网", "https://news.bjx.com.cn/",
         "全国规模最大的光氢储一体化项目全面建成投运，探索光伏制氢、储能协同的清洁能源利用新模式。",
         ["光氢储", "一体化", "新能源"]),
        ("中电联发布《2026年三季度全国电力供需形势分析预测报告》", "行业",
         "中电联", "https://www.cec.org.cn/",
         "中电联发布三季度电力供需形势报告，分析用电量增长、装机结构变化与电力供需平衡态势。",
         ["中电联", "供需形势", "报告"]),
        ("南方电网首个北斗领域国家标准正式发布", "技术",
         "南方电网", "https://www.csg.cn/",
         "南方电网主导的北斗领域国家标准正式发布，推动北斗技术在电力行业的规模化应用。",
         ["南方电网", "北斗", "标准"]),
        ("山东印发《山东省电力市场监管办法》", "市场",
         "北极星电力网", "https://news.bjx.com.cn/",
         "山东省印发电力市场监管办法，规范电力市场交易行为，完善市场监管机制。",
         ["山东", "市场监管", "办法"]),
        ("海南首个独立构网型储能电站成功黑启动", "技术",
         "中电联", "https://www.cec.org.cn/",
         "海南首个独立构网型储能电站成功实现黑启动，为电网极端场景下的恢复供电提供新方案。",
         ["储能", "黑启动", "构网型"]),
        ("湖南送广东首次跨电网经营区中长期电力交易达成", "市场",
         "中电联", "https://www.cec.org.cn/",
         "湖南送广东首次跨电网经营区中长期电力交易达成，探索跨省区电力市场化交易新路径。",
         ["跨省交易", "中长期", "电力市场"]),
    ]
    for i, (title, cat, source, url, summary, tags) in enumerate(seed):
        dt = now - timedelta(hours=i * 4)
        iso = to_iso(dt)
        it = Item(
            id=make_id(url + title, title),
            title=title,
            summary=summary,
            url=url,
            source=source,
            category=cat,
            published_at=iso,
            fetched_at=now_iso(),
            heat=parse_heat(title + summary, dt),
            tags=tags,
        )
        enrich(it)
        store.upsert(it)
