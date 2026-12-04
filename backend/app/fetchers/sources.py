"""数据源配置：电力行业公开政策与新闻源

全部为 Playwright 动态抓取源（实测可抓），均从列表页提取标题 + 链接，
并从 URL 中解析发布日期。实际部署时应遵守各来源的 robots 协议与使用条款，
保持低频、只读访问。
"""
from __future__ import annotations

from .playwright_fetcher import PlaywrightFetcher

# 日期模式：国家能源局 /20261127/...
NEA_PATTERN = r"/(\d{4})(\d{2})(\d{2})/"
# 日期模式：发改委 / 南方电网 均为 .../t20261023_140xxx.html
T_DATE_PATTERN = r"t(\d{4})(\d{2})(\d{2})_"

# 电力相关关键词（用于过滤时政/无关内容）
POWER_KEYWORDS = (
    "电力", "电网", "电价", "发电", "用电", "供电", "能源", "储能",
    "光伏", "风电", "核电", "煤电", "水电", "氢能", "绿电", "新能源",
    "装机", "负荷", "碳", "保供", "输电", "配电", "特高压", "虚拟电厂",
)

REAL_SOURCES = [
    # ---------------- 国家能源局 ----------------
    PlaywrightFetcher(
        name="国家能源局·能源要闻",
        url="https://www.nea.gov.cn/xwzx/nyyw.htm",
        source="国家能源局",
        category="政策",
        tags=["能源局", "能源要闻", "政策"],
        domain_filter="nea.gov.cn",
        url_date_pattern=NEA_PATTERN,
        title_blacklist=("查看更多", "返回", "首页", "English", "手机版", "网站地图"),
        max_items=20,
    ),
    # ---------------- 国家发改委·政策发布 ----------------
    PlaywrightFetcher(
        name="国家发改委·政策发布",
        url="https://www.ndrc.gov.cn/xxgk/zcfb/",
        source="国家发改委",
        category="政策",
        tags=["发改委", "政策", "能源"],
        domain_filter="ndrc.gov.cn/xxgk",
        url_date_pattern=T_DATE_PATTERN,
        title_blacklist=("查看更多", "返回", "首页", "English", "网站地图", "打印"),
        title_keywords=POWER_KEYWORDS,
        max_items=15,
    ),
    # ---------------- 中电联·行业动态 ----------------
    PlaywrightFetcher(
        name="中电联·行业动态",
        url="https://www.cec.org.cn/",
        source="中电联",
        category="行业",
        tags=["中电联", "行业", "统计"],
        domain_filter="cec.org.cn/detail",
        title_blacklist=("查看更多", "返回", "首页", "English"),
        # 中电联首页混杂时政新闻，用关键词白名单只保留电力相关
        title_keywords=POWER_KEYWORDS + ("供需", "交易", "燃煤", "统计"),
        max_items=15,
    ),
    # ---------------- 南方电网·公司要闻 ----------------
    PlaywrightFetcher(
        name="南方电网·公司要闻",
        url="https://www.csg.cn/xwzx/",
        source="南方电网",
        category="电网",
        tags=["南方电网", "电网", "公司要闻"],
        domain_filter="csg.cn",
        url_date_pattern=T_DATE_PATTERN,
        title_blacklist=("查看更多", "返回", "首页", "English", "网站地图"),
        title_keywords=POWER_KEYWORDS + ("安全生产", "数字化", "调度", "设备"),
        max_items=15,
    ),
]

# 说明：
# - 北极星电力网（bjx.com.cn）等站点存在验证页反爬，未启用。
# - 国家电网（sgcc.com.cn）列表为 iframe/异步加载，暂未稳定抓取。
ALL_SOURCES = REAL_SOURCES
