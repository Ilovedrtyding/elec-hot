"""Vercel Serverless 入口

复用 backend/app 里的 FastAPI 应用，运行在「只读快照」模式：
- 数据来自随函数一起打包的 api/data/items.json
- 不启动后台定时线程（Serverless 无常驻进程）
- 不做浏览器抓取（Chromium 无法运行在函数内），数据由 GitHub Actions 定时刷新
"""
from __future__ import annotations

import os
import sys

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
    """兜底：若平台把路径改写成了函数自身的地址，尝试还原原始 /api/... 路径"""
    path = request.scope.get("path", "")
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
