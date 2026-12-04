# 电力热 Elec-Hot ⚡

面向**电力行业**的政策与动态精选站。视觉与布局完全对齐 [AIHOT](https://aihot.news)（设计令牌取自其线上 CSS），数据由 Playwright 无头浏览器抓取国家能源局、国家发改委、中电联、南方电网等公开信息源。

支持**本地开发**与 **Vercel 线上部署**两种运行形态。

---

## 架构

线上采用「静态前端 + Serverless API + 快照数据」三层结构：

```
GitHub Actions（每天 09:00）
  └─ Playwright 抓取 4 个官方源
      └─ 生成 api/data/items.json 快照并提交
          └─ Vercel 检测到提交 → 自动重新部署
              ├─ /            静态前端（CDN 托管 public/）
              └─ /api/v1/*    FastAPI Serverless 函数（只读读取快照）
```

**为什么抓取不能跑在 Vercel 上**：Serverless 函数有 250MB 体积上限（Chromium 一个就 300MB+），且缺少系统依赖库，浏览器内核无法启动；同时函数文件系统只读，定时调度器也无常驻进程。因此抓取放在 GitHub Runner（完整 Linux 环境，可装浏览器），Vercel 只负责读取与展示。

---

## 部署到 Vercel

### 方式一：网页导入（推荐，可自动部署）

1. **把仓库推到 GitHub**

   ```bash
   cd elec-hot
   git remote add origin https://github.com/<你的用户名>/elec-hot.git
   git push -u origin main
   ```

2. **Vercel 导入项目**

   打开 https://vercel.com/new → 选择该仓库 → 其余保持默认（Framework Preset 选 **Other**，Root Directory 保持 `.`）→ Deploy。

   `vercel.json` 已声明全部配置，无需手填构建命令：

   | 配置项 | 值 | 说明 |
   |---|---|---|
   | `outputDirectory` | `public` | 静态前端目录 |
   | `functions.includeFiles` | `{backend/**,api/data/**}` | 把后端代码与数据快照打包进函数 |
   | `rewrites` | `/api/(.*)` → `/api/index` | 所有 API 请求交给 FastAPI |

3. **之后每次 `git push` 都会自动重新部署**，GitHub Actions 每日提交的快照也会触发部署。

### 方式二：命令行部署

```bash
cd elec-hot
npx vercel login          # 首次需浏览器授权
npx vercel                # 部署到预览环境，返回预览链接
npx vercel --prod         # 部署到生产环境
```

### 部署后自检

```bash
curl https://<你的域名>/api/v1/status
# 期望返回 environment: "serverless"、scraping_enabled: false、total_items: 52
```

---

## 数据更新

线上数据由 `.github/workflows/refresh-data.yml` 每日自动刷新：

- **触发时间**：每天 01:00 UTC（北京时间 09:00），也可在 Actions 页面手动 `Run workflow`
- **执行内容**：安装 Chromium → 运行 `scripts/refresh_snapshot.py` → 抓取 4 个源 → 剔除过期（>45 天）与占位条目 → 提交 `api/data/`
- **无变化时不会产生空提交**

本地手动刷新（需本机已装 Playwright）：

```bash
python scripts/refresh_snapshot.py            # 抓取并更新快照
python scripts/refresh_snapshot.py --no-fetch # 只整理既有快照
git add api/data && git commit -m "chore(data): 手动刷新" && git push
```

快照产物：

| 文件 | 内容 |
|---|---|
| `api/data/items.json` | 条目数组（Store 直接读取，含 score / recommend / heat） |
| `api/data/meta.json` | 生成时间、总数、来源与分类分布 |

---

## 本地开发

```bash
cd elec-hot/backend
pip install -r requirements.txt
pip install playwright && python -m playwright install chromium
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

访问 http://127.0.0.1:8000 。本地模式下：

- 数据读写 `backend/app/data/items.json`（已 gitignore），**不读**线上快照
- `/api/v1/refresh` 可真实触发抓取
- apscheduler 每 30 分钟自动刷新
- FastAPI 同时托管 `public/` 静态前端

---

## 项目结构

```
elec-hot/
├── api/
│   ├── index.py                     # Vercel Serverless 入口（ASGI）
│   └── data/                        # 部署用数据快照（已提交）
│       ├── items.json
│       └── meta.json
├── public/                          # 静态前端（Vercel CDN 托管）
│   ├── index.html
│   └── static/{style.css, app.js}
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI 路由 + 定时调度
│   │   ├── models.py                # Item 数据模型（含 score / recommend）
│   │   ├── store.py                 # 存储层（内存 + JSON，支持只读模式）
│   │   └── fetchers/
│   │       ├── base.py              # 抓取基类 + 热度算法
│   │       ├── playwright_fetcher.py # Playwright 动态抓取器
│   │       ├── sources.py           # 4 个真实数据源配置
│   │       ├── scoring.py           # 评分 + 推荐理由生成
│   │       ├── rss.py / html_list.py # 可扩展抓取器（备用）
│   │       └── runner.py            # 抓取编排 + 正文抓取 + 种子数据
│   └── requirements.txt             # 本地开发依赖
├── scripts/refresh_snapshot.py      # 快照生成脚本（CI 与本地共用）
├── .github/workflows/refresh-data.yml # 每日抓取工作流
├── requirements.txt                 # Vercel 函数依赖（不含 playwright）
└── vercel.json
```

### 环境变量（由 `api/index.py` 自动设置，无需手工配置）

| 变量 | 线上值 | 作用 |
|---|---|---|
| `ELEC_HOT_SERVERLESS` | `1` | 标记 Serverless 模式 |
| `ELEC_HOT_READ_ONLY` | `1` | 禁用写盘（函数文件系统只读） |
| `ELEC_HOT_NO_SCHEDULER` | `1` | 不启动后台定时线程 |
| `ELEC_HOT_DATA_FILE` | `api/data/items.json` | 指向打包进函数的快照 |

---

## 设计系统（复刻 AIHOT）

所有色值、字号、圆角、阴影、动效均取自 AIHOT 线上样式表 `root-C0mA2Eed.css`：

| 令牌 | 浅色 | 暗色 |
|---|---|---|
| `--bg` 背景 | `#faf9f6` 暖米白 | `#13191c` |
| `--surface` 卡片 | `#fff` | `#1a2226` |
| `--ink` 主文字 | `#202a30` | `#e7eceb` |
| `--accent` 主色 | `#176b75` 墨青 | `#12ccd8` |
| `--hot` 热点 | `#b3402a` 砖红 | `#d86a52` |
| `--amber-ink` 精选 | `#7c5a24` | `#d3b26a` |
| `--line` 描边 | `#dfe4e1` | `#ffffff14` |

- 圆角：mark 5 / control 8 / tile 10 / **card 12** / panel 14 / sheet 16
- 阴影：`--shadow-card: 0 1px 2px #202a3006`，hover `0 3px 12px #202a300e`
- 动效：`--ease-out-quart: cubic-bezier(.25,1,.5,1)`，feedback 150ms，move 240ms
- 字号体系：micro 10 / caption 11~12.5 / label 13~13.5 / body 14~16.5 / heading 18~21

### 布局特征

- **左侧固定导航栏**（桌面 184~200px），无顶部导航栏
- 主区单列居中（720px），顶部 2px 滚动进度条
- **时间轴三列**：`64px 时间 | 22px 竖线+圆点 | 卡片`
- **当前热点卡片**：右上角砖红径向渐变光晕 + 脉冲红点 + 前 3 名分色排名
- 精选/全部 Tab + 分类胶囊，日期分组吸顶
- 精选徽章（琥珀）、AI 评分徽章（墨青 ring）、推荐理由（琥珀前缀）
- 移动端：顶部 48px 条 + 底部导航，侧栏隐藏

---

## 数据源（实测状态）

| 来源 | 页面 | 状态 | 说明 |
|---|---|---|---|
| 国家能源局 | `nea.gov.cn/xwzx/nyyw.htm` | ✅ 20 条 | 能源要闻，日期从 URL 解析 |
| 中电联 | `cec.org.cn` | ✅ 16 条 | 行业动态，关键词白名单过滤时政 |
| 南方电网 | `csg.cn/xwzx/` | ✅ 13 条 | 公司要闻，排除微信外链 |
| 国家发改委 | `ndrc.gov.cn/xxgk/zcfb/` | ✅ 3 条 | 政策发布，涉能源电力条目 |
| 北极星电力网 | `bjx.com.cn` | ❌ | 验证页反爬，未启用 |
| 国家电网 | `sgcc.com.cn` | ❌ | 列表异步加载，未稳定 |

均从列表页提取标题 + 链接，日期由 URL 正则解析（`/YYYYMMDD/` 或 `tYYYYMMDD_`），并做电力关键词过滤。

---

## API

| 接口 | 说明 | 线上可用 |
|---|---|---|
| `GET /api/v1/daily?window=30d&category=政策` | 按日期分组的资讯流 | ✅ |
| `GET /api/v1/latest?window=30d&limit=20&offset=0` | 平铺最新动态（支持分页） | ✅ |
| `GET /api/v1/hot?limit=20` | 热点事件聚合 | ✅ |
| `GET /api/v1/search?q=电力&window=30d` | 关键词搜索 | ✅ |
| `GET /api/v1/items/{id}` | 单条详情 | ✅ |
| `GET /api/v1/items/{id}/content?fetch=true` | 文章正文（需浏览器，线上返回空） | ⚠️ |
| `GET /api/v1/categories` / `/sources` / `/status` | 分类、来源、状态 | ✅ |
| `GET /api/v1/refresh` | 手动触发抓取 | ❌ 线上返回 `disabled` |

## 声明

本站为技术演示项目，抓取内容均为公开发布的信息，仅供学习与行业资讯参考，版权归原发布机构所有。实际部署应遵守各来源的 robots 协议与使用条款，保持低频只读访问。
