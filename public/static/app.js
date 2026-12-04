// 电力热 Elec-Hot 前端逻辑（对齐 AIHOT 布局）
(function () {
  'use strict';

  const state = {
    view: 'latest',      // latest | hot | about
    mode: 'featured',    // featured | all
    category: '',
    window: '30d',
    keyword: '',
  };

  // 全量缓存，供热点点击定位到详情
  let allItems = [];
  let hotEvents = [];

  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));

  const feedList = $('#feed-list');
  const hotList = $('#hot-list');
  const hotCard = $('#hot-card');
  const loadingEl = $('#loading');
  const emptyEl = $('#empty-note');
  const modeTabs = $('#mode-tabs');
  const categoryBar = $('#category-bar');
  const mobileTitle = $('#mobile-title');

  /* ---------------- API 访问层 ----------------
     本地/常规部署直接请求 /api/v1/xxx。
     若平台做了 rewrite 导致函数拿不到原始路径（返回 404），
     自动回退到 /api/index?__p=/api/v1/xxx 通道，并在本次会话内记住该模式。 */
  const api = { qsMode: false, probed: false };

  function qsUrl(path) {
    const [p, q] = path.split('?');
    return `/api/index?__p=${encodeURIComponent(p)}${q ? `&${q}` : ''}`;
  }

  function buildUrl(path) {
    return api.qsMode ? qsUrl(path) : path;
  }

  async function apiFetch(path, opts) {
    const res = await fetch(buildUrl(path), opts);
    // 仅在「路径被改写」的典型症状（404/405）且尚未探测时，试一次 __p 通道
    if (!api.qsMode && !api.probed && (res.status === 404 || res.status === 405)) {
      api.probed = true;
      const retry = await fetch(qsUrl(path), opts);
      if (retry.ok) {
        api.qsMode = true;
        return retry;
      }
    }
    return res;
  }

  /* ---------------- 工具 ---------------- */

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
  }

  // HH:MM（对齐 AIHOT 时间轴左列格式）
  function hhmm(iso) {
    if (!iso) return '--:--';
    try {
      const d = new Date(iso);
      const h = String(d.getHours()).padStart(2, '0');
      const m = String(d.getMinutes()).padStart(2, '0');
      return `${h}:${m}`;
    } catch (e) { return '--:--'; }
  }

  function fmtRel(iso) {
    if (!iso) return '';
    try {
      const diff = (Date.now() - new Date(iso)) / 1000;
      if (diff < 60) return '刚刚';
      if (diff < 3600) return Math.floor(diff / 60) + ' 分钟前';
      if (diff < 86400) return Math.floor(diff / 3600) + ' 小时前';
      const d = new Date(iso);
      return `${d.getMonth() + 1}月${d.getDate()}日`;
    } catch (e) { return ''; }
  }

  function fmtDay(dateStr) {
    const d = new Date(dateStr + 'T00:00:00');
    const now = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    const todayStr = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const yst = new Date(now.getTime() - 86400000);
    const ystStr = `${yst.getFullYear()}-${pad(yst.getMonth() + 1)}-${pad(yst.getDate())}`;

    let label;
    if (dateStr === todayStr) label = '今天';
    else if (dateStr === ystStr) label = '昨天';
    else label = `${d.getMonth() + 1}月${d.getDate()}日`;

    const wd = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][d.getDay()];
    return { label, wd };
  }

  /* ---------------- 渲染：资讯条目（时间轴三列） ---------------- */

  function renderItem(it) {
    const score = it.score
      ? `<span class="badge-score" title="AI 评分 ${it.score}/100">
           <span class="s-label">AI 评分</span>
           <span class="s-div"></span>
           <span class="s-num">${it.score}</span>
         </span>`
      : '';

    const featured = (it.score >= 75 || it.heat >= 70)
      ? '<span class="badge-featured">精选</span>' : '';

    const avatar = `<span class="item-avatar">${esc((it.source || '?').slice(0, 1))}</span>`;

    const recommend = it.recommend
      ? `<div class="item-recommend"><span class="rec-label">推荐理由</span>${esc(it.recommend)}</div>`
      : '';

    const summary = it.summary && it.summary !== it.title
      ? `<div class="item-summary">${esc(it.summary)}</div>` : '';

    return `
      <div class="item-row fade-up">
        <time class="item-time" datetime="${esc(it.published_at)}">${hhmm(it.published_at)}</time>
        <span class="item-rail" aria-hidden="true"></span>
        <article class="card item-card"
                 data-id="${esc(it.id)}"
                 data-url="${esc(it.url)}"
                 data-title="${esc(it.title)}"
                 data-source="${esc(it.source)}"
                 data-cat="${esc(it.category)}"
                 data-time="${hhmm(it.published_at)}"
                 data-summary="${esc(it.summary || '')}"
                 data-recommend="${esc(it.recommend || '')}">
          <header class="item-header">
            <span class="item-source-wrap">
              ${avatar}
              <span class="item-source">${esc(it.source)}</span>
            </span>
            <span class="item-cat-label">${esc(it.category)}</span>
            ${featured}
            <span class="item-head-right">
              <span class="heat-inline" title="热度指数"><span class="num">${it.heat || 0}</span> 热度</span>
              ${score}
            </span>
          </header>
          <h3 class="item-title">${esc(it.title)}</h3>
          ${summary}
          ${recommend}
        </article>
      </div>`;
  }

  function renderDayGroup(day) {
    const { label, wd } = fmtDay(day.date);
    return `
      <section class="day-group" data-date="${esc(day.date)}">
        <div class="day-bar">
          <span class="day-date">${label}</span>
          <span class="day-week">${wd}</span>
          <span class="day-count">· <span class="num">${day.count}</span> 条</span>
        </div>
        <div class="feed-day">
          ${day.items.map(renderItem).join('')}
        </div>
      </section>`;
  }

  /* ---------------- 渲染：热点榜 ---------------- */

  function renderHot(events, compact) {
    if (!events.length) {
      hotList.innerHTML = `<li class="state-note" style="padding:20px 0">暂无热点数据</li>`;
      return;
    }
    hotList.innerHTML = events.map((e, i) => `
      <li>
        <a data-hot-title="${esc(e.title)}" data-hot-id="${esc(e.id || '')}">
          <span class="hot-rank">${i + 1}</span>
          <span class="hot-item-title" title="${esc(e.title)}">${esc(e.title)}</span>
          <span class="hot-heat"><span class="num">${e.heat || 0}</span> 热度</span>
        </a>
      </li>`).join('');
  }

  /* ---------------- 渲染：完整热点视图 ---------------- */

  function renderHotView() {
    if (!hotEvents.length) {
      feedList.innerHTML = `<div class="state-note">暂无热点数据</div>`;
      return;
    }
    feedList.innerHTML = `
      <section class="day-group">
        <div class="day-bar">
          <span class="day-date">当前热点</span>
          <span class="day-count">· <span class="num">${hotEvents.length}</span> 条</span>
        </div>
        <div class="feed-day">
          ${hotEvents.map((e, i) => `
            <div class="item-row fade-up">
              <time class="item-time">${String(i + 1).padStart(2, '0')}</time>
              <span class="item-rail" aria-hidden="true"></span>
              <article class="card item-card"
                       data-hot-title="${esc(e.title)}"
                       data-hot-id="${esc(e.id || '')}">
                <header class="item-header">
                  <span class="item-source-wrap">
                    <span class="item-avatar">${esc((e.category || '热').slice(0, 1))}</span>
                    <span class="item-source">${esc(e.category || '热点')}</span>
                  </span>
                  <span class="item-cat-label">${e.item_count || 1} 条聚合</span>
                  <span class="item-head-right">
                    <span class="badge-score" title="热度 ${e.heat}">
                      <span class="s-label">热度</span>
                      <span class="s-div"></span>
                      <span class="s-num">${e.heat || 0}</span>
                    </span>
                  </span>
                </header>
                <h3 class="item-title">${esc(e.title)}</h3>
                ${e.summary ? `<div class="item-summary">${esc(e.summary)}</div>` : ''}
                <div class="item-foot">
                  <span>最新：${fmtRel(e.latest_at)}</span>
                </div>
              </article>
            </div>`).join('')}
        </div>
      </section>`;
  }

  /* ---------------- 数据加载 ---------------- */

  async function loadLatest() {
    loadingEl.hidden = false;
    emptyEl.hidden = true;
    feedList.innerHTML = '';

    try {
      if (state.keyword) {
        const r = await apiFetch(`/api/v1/search?q=${encodeURIComponent(state.keyword)}&window=${state.window}&limit=100`);
        const data = await r.json();
        const items = data.items || [];
        allItems = items;
        if (!items.length) {
          emptyEl.hidden = false;
          emptyEl.textContent = `未找到与「${state.keyword}」相关的内容`;
        } else {
          feedList.innerHTML = `<div class="feed-day">${items.map(renderItem).join('')}</div>`;
        }
      } else {
        const url = `/api/v1/daily?window=${state.window}&limit=200` +
          (state.category ? `&category=${encodeURIComponent(state.category)}` : '');
        const r = await apiFetch(url);
        const data = await r.json();
        let days = data.days || [];

        // 缓存全部条目（供热点定位）
        allItems = days.flatMap(d => d.items || []);

        // 精选模式：保留高分/高热度
        if (state.mode === 'featured') {
          days = days.map(d => ({
            ...d,
            items: d.items
              .filter(it => (it.score >= 70) || (it.heat >= 55))
              .sort((a, b) => b.heat - a.heat)
          })).filter(d => d.items.length > 0);
        }

        if (!days.length) {
          emptyEl.hidden = false;
          emptyEl.textContent = state.mode === 'featured'
            ? '精选暂无内容，试试切换到「全部」'
            : '暂无内容，试试切换分类';
        } else {
          feedList.innerHTML = days.map(renderDayGroup).join('');
        }
      }
    } catch (e) {
      emptyEl.hidden = false;
      emptyEl.textContent = '加载失败，请确认后端服务已启动';
    } finally {
      loadingEl.hidden = true;
    }
  }

  async function loadHot() {
    try {
      const r = await apiFetch('/api/v1/hot?limit=20');
      const data = await r.json();
      hotEvents = data.events || [];
      renderHot(hotEvents.slice(0, 6));
      hotCard.hidden = hotEvents.length === 0;
    } catch (e) {
      hotList.innerHTML = `<li class="state-note" style="padding:16px 0">热点加载失败</li>`;
    }
  }

  async function loadStatus() {
    try {
      const r = await apiFetch('/api/v1/status');
      const d = await r.json();
      const at = d.last_refresh && d.last_refresh.at;
      $('#footer-status').textContent =
        `已收录 ${d.total_items || 0} 条 · 更新于 ${at ? fmtRel(at) : '—'}`;
    } catch (e) {}
  }

  /* ---------------- 视图切换 ---------------- */

  function refresh() {
    const titles = { latest: '最新动态', hot: '当前热点', about: '关于本站' };
    const t = state.keyword ? `搜索：${state.keyword}` : titles[state.view];
    if (mobileTitle) mobileTitle.textContent = t;

    const isLatest = state.view === 'latest';
    modeTabs.hidden = !isLatest;
    categoryBar.hidden = !isLatest;
    hotCard.hidden = !isLatest || hotEvents.length === 0;

    if (state.view === 'hot') {
      renderHotView();
    } else if (state.view === 'about') {
      renderAbout();
    } else {
      loadLatest();
    }
  }

  function renderAbout() {
    feedList.innerHTML = `
      <section class="day-group">
        <div class="day-bar"><span class="day-date">关于本站</span></div>
        <div class="feed-day">
          <article class="card item-card" style="cursor:default">
            <h3 class="item-title" style="margin-top:0">⚡ 电力热 Elec-Hot</h3>
            <div class="item-summary" style="-webkit-line-clamp:999;margin-top:8px">
              面向电力行业的政策与动态精选站。聚合国家能源局、中电联等公开信息源，
              按日期时间线展示，并提供 AI 评分与推荐理由帮助你快速判断信息价值。
            </div>
            <div class="item-foot" style="margin-top:12px">
              <span>数据来源：国家能源局 · 中电联</span>
            </div>
          </article>
          <article class="card item-card" style="cursor:default;margin-top:12px">
            <h3 class="item-title" style="margin-top:0;font-size:15px">声明</h3>
            <div class="item-summary" style="-webkit-line-clamp:999;margin-top:8px">
              本站为技术演示项目，抓取内容均为公开发布的信息，仅供学习与行业资讯参考。
              版权归原发布机构所有，点击条目可查看原文链接。
            </div>
          </article>
        </div>
      </section>`;
  }

  function setActiveView(view) {
    $$('.nav-link[data-view]').forEach(l => l.classList.toggle('active', l.dataset.view === view));
    $$('.bn-item').forEach(b => b.classList.toggle('active', b.dataset.view === view));
    if (view !== 'latest') {
      $$('.nav-link[data-cat]').forEach(l => l.classList.remove('active'));
    }
  }

  /* ---------------- 详情弹层 ---------------- */

  async function openDetail({ id, url, title, source, cat, time, summary, recommend }) {
    $('#detail-title').textContent = title || '';
    $('#detail-meta').innerHTML =
      `<span class="m-source">${esc(source || '')}</span>` +
      `<span class="m-dot">·</span><span>${esc(cat || '')}</span>` +
      `<span class="m-dot">·</span><span class="mono">${esc(time || '')}</span>`;
    $('#detail-summary').textContent = summary || recommend || '';
    const link = $('#detail-link');
    link.href = url || '#';
    link.style.display = url ? '' : 'none';

    const contentEl = $('#detail-content');
    contentEl.textContent = '正在抓取正文…';

    const modal = $('#detail-modal');
    modal.hidden = false;
    document.body.style.overflow = 'hidden';

    if (!id) {
      contentEl.textContent = '（该条目无正文缓存，请点击下方「阅读原文」查看）';
      return;
    }
    try {
      const r = await apiFetch(`/api/v1/items/${encodeURIComponent(id)}/content?fetch=true`);
      const d = await r.json();
      contentEl.textContent = d.content || '（未抓取到正文，可点击「阅读原文」查看）';
    } catch (e) {
      contentEl.textContent = '正文抓取失败，可点击「阅读原文」查看。';
    }
  }

  function closeDetail() {
    $('#detail-modal').hidden = true;
    document.body.style.overflow = '';
  }

  // 从热点定位到资讯详情
  function jumpFromHot(title, hotId) {
    const hit = allItems.find(it =>
      (hotId && it.id === hotId) ||
      it.title === title ||
      (it.title && title && (it.title.includes(title) || title.includes(it.title)))
    );
    if (hit) {
      openDetail({
        id: hit.id, url: hit.url, title: hit.title, source: hit.source,
        cat: hit.category, time: hhmm(hit.published_at),
        summary: hit.summary, recommend: hit.recommend,
      });
      return true;
    }
    return false;
  }

  /* ---------------- 事件绑定 ---------------- */

  // 左侧导航（视图）
  document.addEventListener('click', (e) => {
    const viewEl = e.target.closest('[data-view]');
    if (viewEl) {
      e.preventDefault();
      state.view = viewEl.dataset.view;
      state.keyword = '';
      state.category = '';
      const input = $('#search-input');
      if (input) input.value = '';
      $$('.chip').forEach(c => c.classList.toggle('active', c.dataset.cat === ''));
      setActiveView(state.view);
      refresh();
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }

    // 左侧导航（分类）
    const catEl = e.target.closest('.nav-link[data-cat]');
    if (catEl) {
      e.preventDefault();
      state.category = catEl.dataset.cat;
      state.keyword = '';
      state.view = 'latest';
      const input = $('#search-input');
      if (input) input.value = '';
      $$('.nav-link[data-cat]').forEach(l => l.classList.toggle('active', l.dataset.cat === state.category));
      $$('.chip').forEach(c => c.classList.toggle('active', c.dataset.cat === state.category));
      setActiveView('latest');
      refresh();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  });

  // 分类 chip
  categoryBar.addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    state.category = chip.dataset.cat;
    state.keyword = '';
    state.view = 'latest';
    const input = $('#search-input');
    if (input) input.value = '';
    $$('.chip').forEach(c => c.classList.toggle('active', c === chip));
    $$('.nav-link[data-cat]').forEach(l => l.classList.toggle('active', l.dataset.cat === state.category));
    setActiveView('latest');
    refresh();
  });

  // 精选/全部
  modeTabs.addEventListener('click', (e) => {
    const tab = e.target.closest('.mode-tab');
    if (!tab) return;
    $$('.mode-tab').forEach(t => t.classList.toggle('active', t === tab));
    state.mode = tab.dataset.mode;
    if (state.view === 'latest') loadLatest();
  });

  // 搜索
  function doSearch() {
    const v = $('#search-input').value.trim();
    state.keyword = v;
    state.view = 'latest';
    state.category = '';
    $$('.chip').forEach(c => c.classList.toggle('active', c.dataset.cat === ''));
    $$('.nav-link[data-cat]').forEach(l => l.classList.remove('active'));
    setActiveView('latest');
    refresh();
  }
  $('#search-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); doSearch(); }
    if (e.key === 'Escape') { e.target.value = ''; state.keyword = ''; refresh(); }
  });
  $('#search-form').addEventListener('submit', (e) => { e.preventDefault(); doSearch(); });

  // 「/」聚焦搜索
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement.tagName !== 'INPUT') {
      e.preventDefault();
      $('#search-input').focus();
    }
  });

  // 资讯条目点击 → 详情
  feedList.addEventListener('click', (e) => {
    const card = e.target.closest('.item-card');
    if (!card) return;

    // 热点视图卡片
    if (card.dataset.hotTitle) {
      if (jumpFromHot(card.dataset.hotTitle, card.dataset.hotId)) return;
      state.keyword = card.dataset.hotTitle.slice(0, 8);
      $('#search-input').value = state.keyword;
      state.view = 'latest';
      setActiveView('latest');
      refresh();
      return;
    }

    openDetail({
      id: card.dataset.id,
      url: card.dataset.url,
      title: card.dataset.title,
      source: card.dataset.source,
      cat: card.dataset.cat,
      time: card.dataset.time,
      summary: card.dataset.summary,
      recommend: card.dataset.recommend,
    });
  });

  // 热点榜点击
  hotList.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-hot-title]');
    if (!a) return;
    e.preventDefault();
    if (jumpFromHot(a.dataset.hotTitle, a.dataset.hotId)) return;
    state.keyword = a.dataset.hotTitle.slice(0, 8);
    $('#search-input').value = state.keyword;
    state.view = 'latest';
    setActiveView('latest');
    refresh();
  });

  // 弹层关闭
  $('#modal-close').addEventListener('click', closeDetail);
  $('#modal-mask').addEventListener('click', closeDetail);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('#detail-modal').hidden) closeDetail();
  });

  /* ---------------- 主题 ---------------- */

  function applyTheme(dark) {
    if (dark) document.documentElement.setAttribute('data-theme', 'dark');
    else document.documentElement.removeAttribute('data-theme');
    $$('.theme-toggle').forEach(b => { b.textContent = dark ? '☀️' : '🌙'; });
  }

  const saved = localStorage.getItem('elec-hot-theme');
  const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  applyTheme(saved ? saved === 'dark' : (prefersDark && saved !== 'light'));

  $$('.theme-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const dark = document.documentElement.getAttribute('data-theme') !== 'dark';
      applyTheme(dark);
      localStorage.setItem('elec-hot-theme', dark ? 'dark' : 'light');
    });
  });

  /* ---------------- 滚动进度条 ---------------- */

  const progressBar = $('#scroll-progress');
  function updateProgress() {
    if (!progressBar) return;
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const p = max > 0 ? (window.scrollY / max) * 100 : 0;
    progressBar.style.width = Math.min(100, Math.max(0, p)).toFixed(2) + '%';
  }
  window.addEventListener('scroll', updateProgress, { passive: true });
  window.addEventListener('resize', updateProgress);

  /* ---------------- 初始化 ---------------- */

  refresh();
  loadHot();
  loadStatus();
  updateProgress();
})();
