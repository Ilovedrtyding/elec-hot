"""评分与推荐理由生成（规则引擎）

仿 AIHOT 的「AI 评分」与「推荐理由」：
- score: 0-100，基于标题关键词权重、来源权威度、新鲜度综合计算
- recommend: 一段面向读者的推荐理由

（生产环境可替换为 LLM 生成，此处用规则引擎保证离线可用）
"""
from __future__ import annotations

import re
from datetime import datetime

from .base import BJT

# 关键词权重（政策/事件重要性）
KEYWORD_WEIGHTS = {
    # 政策文件类（高权重）
    "印发": 8, "通知": 7, "意见": 8, "办法": 8, "规划": 9, "方案": 8,
    "条例": 8, "细则": 7, "发布": 6, "修订": 6, "征求意见": 6,
    # 行业热点
    "新型电力系统": 9, "碳中和": 8, "碳达峰": 8, "储能": 7, "电价": 7,
    "现货": 7, "市场化": 7, "绿电": 7, "特高压": 7, "虚拟电厂": 7,
    "首": 6, "首个": 8, "首次": 8, "最大": 7, "第一": 7,
    "十五五": 8, "保供": 7, "迎峰度夏": 7, "迎峰度冬": 7,
}

# 来源权威度
SOURCE_WEIGHT = {
    "国家能源局": 15, "国家发改委": 15, "国家电网": 13, "南方电网": 13,
    "中电联": 12, "北极星电力网": 10, "中国能源报": 10,
}

# 分类推荐话术模板
CATEGORY_INTRO = {
    "政策": "政策",
    "电网": "电网",
    "新能源": "新能源",
    "市场": "电力市场",
    "行业": "行业",
    "技术": "技术",
}


def _topic_from_title(title: str) -> str:
    """从标题提取核心主题词，用于推荐理由"""
    for kw in ["新型电力系统", "储能", "电价", "现货", "绿电", "特高压", "虚拟电厂",
               "碳中和", "碳达峰", "光伏", "风电", "核电", "水电", "煤电", "氢能",
               "充电", "保供", "迎峰度夏", "迎峰度冬", "十五五", "市场化", "电力市场"]:
        if kw in title:
            return kw
    return ""


def compute_score(title: str, source: str, published_at: str) -> int:
    """计算 AI 评分（0-100）"""
    score = 50
    for kw, w in KEYWORD_WEIGHTS.items():
        if kw in title:
            score += w
    score += SOURCE_WEIGHT.get(source, 8)
    # 新鲜度：越新越高（最多 +10）
    try:
        dt = datetime.fromisoformat(published_at)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=BJT)
        age_hours = max(0, (datetime.now(BJT) - dt.astimezone(BJT)).total_seconds() / 3600)
        score += max(0, 10 - age_hours / 24)
    except Exception:
        pass
    return max(40, min(99, int(score)))


def make_recommend(title: str, category: str, source: str, summary: str) -> str:
    """生成推荐理由"""
    topic = _topic_from_title(title)
    cat = CATEGORY_INTRO.get(category, "电力")
    if topic:
        intro = f"围绕「{topic}」这一{cat}热点，"
    else:
        intro = f"这是一条{cat}动态，"
    # 依据标题特征补充说明
    if any(k in title for k in ["印发", "通知", "意见", "办法", "方案", "规划", "条例", "细则"]):
        intro += "涉及政策文件落地，"
    elif any(k in title for k in ["发布", "开市", "投运", "并网", "建成"]):
        intro += "属重要进展，"
    intro += f"由{source}发布，建议关注其对行业与企业的影响。"
    return intro
