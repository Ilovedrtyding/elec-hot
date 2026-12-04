"""Vercel Serverless 入口

复用 backend/app 里的 FastAPI 应用，运行在「只读快照」模式：
- 数据来自随函数一起打包的 api/data/items.json
- 不启动后台定时线程（Serverless 无常驻进程）
- 不做浏览器抓取（Chromium 无法运行在函数内），数据由 GitHub Actions 定时刷新
"""
from __future__ import annotations

import os
import sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "api", "data")

# 必须在 import app.main 之前设置：store 与调度器会在模块加载时读取这些变量
os.environ.setdefault("ELEC_HOT_SERVERLESS", "1")
os.environ.setdefault("ELEC_HOT_NO_SCHEDULER", "1")
os.environ.setdefault("ELEC_HOT_READ_ONLY", "1")
os.environ.setdefault("ELEC_HOT_DATA_DIR", DATA_DIR)
os.environ.setdefault("ELEC_HOT_DATA_FILE", os.path.join(DATA_DIR, "items.json"))

# 把 backend/ 加入模块搜索路径，使 `import app.main` 可用
sys.path.insert(0, os.path.join(ROOT, "backend"))

from app.main import app  # noqa: E402


@app.middleware("http")
async def _restore_original_path(request, call_next):
    """还原原始 /api/... 路径。

    Serverless 平台做 rewrite 时，函数可能只看到自身地址（/api/index），
    真实路径会丢失。这里按三级优先级还原，任一级命中即可正常工作：
      1) 前端自愈回退显式携带的 ?__p=/api/v1/xxx（确定性最强，query 原样保留）
      2) 平台透传的原始路径请求头
      3) 直接命中（平台未改写路径，理想情况，无需处理）
    """
    path = request.scope.get("path", "")
    scope_qs = request.scope.get("query_string", b"") or b""

    # 1) __p 显式通道：把它从 query 里摘掉，避免污染 FastAPI 的参数解析
    if scope_qs:
        raw_qs = scope_qs.decode("utf-8", "replace")
        pairs = [p for p in raw_qs.split("&") if p]
        target = None
        kept = []
        for pair in pairs:
            key, _, value = pair.partition("=")
            if key == "__p":
                target = unquote(value)
            else:
                kept.append(pair)
        if target and target.startswith("/api/"):
            request.scope["path"] = target.split("?", 1)[0]
            request.scope["query_string"] = "&".join(kept).encode("utf-8")
            request.scope["raw_path"] = request.scope["path"].encode("utf-8")
            return await call_next(request)

    # 2) 平台请求头
    if path in ("/api/index", "/api/index.py", "/api"):
        for header in (
            "x-original-path",
            "x-vercel-original-path",
            "x-forwarded-uri",
            "x-invoke-path",
            "x-matched-path",
        ):
            value = request.headers.get(header)
            if value and value.startswith("/api/"):
                request.scope["path"] = value.split("?", 1)[0]
                break
    return await call_next(request)
