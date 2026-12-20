(function () {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const MAX_UPLOAD_BYTES = 10 * 1024 * 1024; // 10 MB
  const MAX_QUESTION_LEN = 1000;
  const MIN_QUESTION_LEN = 2;

  /**
   * Application state — BYOK API key is kept strictly in memory for the current tab session.
   * Never persisted to localStorage, sessionStorage, cookies, or logs.
   */
  const state = {
    serverMode: 'demo',
    serverModel: 'demo-extractive',
    totalPages: 0,
    totalChunks: 0,
    rateLimit: {
      limit_per_minute: 10,
      remaining_minute: 10,
      limit_per_day: 100,
      remaining_day: 100,
      reset_seconds: 60,
    },
    documents: [],
    selectedDocIds: new Set(),
    hasInitializedSelection: false,
    topK: 4,
    providerOverride: 'default', // 'default' | 'demo' | 'gemini' | 'openai'
    apiKey: '',
    isSending: false,
    isUploading: false,
    isLoadingSamples: false,
    messageCount: 0,
    lockoutUntilMs: 0,
    lockoutTotalSec: 0,
    lockoutDetail: '',
    countdownIntervalId: null,
    backendMode: 'unknown', // 'unknown' | 'server' | 'browser_demo'
    conversation: [],
    theme: 'light',
    inspector: {
      isOpen: false,
      documentId: null,
      filename: '',
      pageNumber: 1,
      totalPages: 1,
      highlightTerms: [],
    },
    analyticsOpen: false,
    summaryOpen: false,
    queryMode: 'ask', // 'ask' | 'compare'
    searchDebounceId: null,
    lastSearchQuery: '',
  };

  /** Cached DOM elements */
  const els = {
    // Header
    mobileSidebarToggle: document.getElementById('mobile-sidebar-toggle'),
    mobileSidebarClose: document.getElementById('mobile-sidebar-close'),
    mobileDocCount: document.getElementById('mobile-doc-count'),
    headerModePill: document.getElementById('header-mode-pill'),
    headerModeLabel: document.getElementById('header-mode-label'),
    headerRateBadge: document.getElementById('header-rate-badge'),
    headerRateText: document.getElementById('header-rate-text'),
    headerRateFill: document.getElementById('header-rate-fill'),
    analyticsBtn: document.getElementById('analytics-btn'),
    exportMdBtn: document.getElementById('export-md-btn'),
    themeToggleBtn: document.getElementById('theme-toggle-btn'),
    apiSettingsToggle: document.getElementById('api-settings-toggle'),

    // Overlay & Sidebar
    overlayBackdrop: document.getElementById('overlay-backdrop'),
    sidebar: document.getElementById('documents-sidebar'),
    sidebarStatsChip: document.getElementById('sidebar-stats-chip'),
    dropzone: document.getElementById('pdf-dropzone'),
    fileInput: document.getElementById('pdf-file-input'),
    uploadProgress: document.getElementById('upload-progress'),
    uploadProgressLabel: document.getElementById('upload-progress-label'),
    loadSamplesBtn: document.getElementById('load-samples-btn'),
    docSearchInput: document.getElementById('doc-search-input'),
    docSearchKbd: document.getElementById('doc-search-kbd'),
    docSearchClear: document.getElementById('doc-search-clear'),
    docSearchMeta: document.getElementById('doc-search-meta'),
    docSearchResults: document.getElementById('doc-search-results'),
    docsScopeSummary: document.getElementById('docs-scope-summary'),
    toggleAllDocsBtn: document.getElementById('toggle-all-docs-btn'),
    documentsList: document.getElementById('documents-list'),
    docsEmptyState: document.getElementById('docs-empty-state'),

    // Sidebar Advanced Settings
    sidebarTopkRange: document.getElementById('sidebar-topk-range'),
    sidebarTopkValue: document.getElementById('sidebar-topk-value'),
    sidebarProviderSelect: document.getElementById('sidebar-provider-select'),
    sidebarApikeyGroup: document.getElementById('sidebar-apikey-group'),
    sidebarApikeyInput: document.getElementById('sidebar-apikey-input'),
    sidebarApikeyToggle: document.getElementById('sidebar-apikey-toggle'),

    // API Drawer
    apiDrawer: document.getElementById('api-settings-drawer'),
    apiDrawerClose: document.getElementById('api-drawer-close'),
    drawerServerMode: document.getElementById('drawer-server-mode'),
    drawerServerModel: document.getElementById('drawer-server-model'),
    drawerTotalPages: document.getElementById('drawer-total-pages'),
    drawerTotalChunks: document.getElementById('drawer-total-chunks'),
    drawerRateMinute: document.getElementById('drawer-rate-minute'),
    drawerRateMinuteFill: document.getElementById('drawer-rate-minute-fill'),
    drawerRateDay: document.getElementById('drawer-rate-day'),
    drawerRateDayFill: document.getElementById('drawer-rate-day-fill'),
    drawerProviderSelect: document.getElementById('drawer-provider-select'),
    drawerApikeyGroup: document.getElementById('drawer-apikey-group'),
    drawerApikeyInput: document.getElementById('drawer-apikey-input'),
    drawerApikeyToggle: document.getElementById('drawer-apikey-toggle'),
    drawerTopkRange: document.getElementById('drawer-topk-range'),
    drawerTopkValue: document.getElementById('drawer-topk-value'),
    resetSettingsBtn: document.getElementById('reset-settings-btn'),
    saveDrawerBtn: document.getElementById('save-drawer-btn'),

    // Main Q&A Stage
    rateBanner: document.getElementById('rate-limit-banner'),
    rateAlertTitle: document.getElementById('rate-alert-title'),
    rateAlertDesc: document.getElementById('rate-alert-desc'),
    rateAlertCountdown: document.getElementById('rate-alert-countdown'),
    rateAlertBarFill: document.getElementById('rate-alert-bar-fill'),

    chatScroll: document.getElementById('chat-scroll'),
    emptyState: document.getElementById('empty-state'),
    samplePromptsGrid: document.getElementById('sample-prompts-grid'),
    conversationToolbar: document.getElementById('conversation-toolbar'),
    conversationMeta: document.getElementById('conversation-meta'),
    resetChatBtn: document.getElementById('reset-chat-btn'),
    messagesFeed: document.getElementById('messages-feed'),

    // Composer
    askForm: document.getElementById('ask-form'),
    modeAskBtn: document.getElementById('mode-ask-btn'),
    modeCompareBtn: document.getElementById('mode-compare-btn'),
    composerScopeIndicator: document.getElementById('composer-scope-indicator'),
    composerScopeText: document.getElementById('composer-scope-text'),
    composerRateHint: document.getElementById('composer-rate-hint'),
    charCounter: document.getElementById('char-counter'),
    questionInput: document.getElementById('question-input'),
    sendBtn: document.getElementById('send-btn'),
    sendBtnLabel: document.getElementById('send-btn-label'),

    // Page Inspector Modal
    pageModal: document.getElementById('page-inspector-modal'),
    pageModalTitle: document.getElementById('page-modal-title'),
    pageModalCounter: document.getElementById('page-modal-counter'),
    pageModalClose: document.getElementById('page-modal-close'),
    pageModalHighlightBar: document.getElementById('page-modal-highlight-bar'),
    pageModalHighlightText: document.getElementById('page-modal-highlight-text'),
    pageModalBody: document.getElementById('page-modal-body'),
    pageModalContent: document.getElementById('page-modal-content'),
    pageModalPrev: document.getElementById('page-modal-prev'),
    pageModalNext: document.getElementById('page-modal-next'),
    pageModalFooterCounter: document.getElementById('page-modal-footer-counter'),

    // RAG Session Analytics Modal
    analyticsModal: document.getElementById('analytics-modal'),
    analyticsSubtitle: document.getElementById('analytics-subtitle'),
    analyticsRefreshBtn: document.getElementById('analytics-refresh-btn'),
    analyticsModalClose: document.getElementById('analytics-modal-close'),
    kpiTotalQueries: document.getElementById('kpi-total-queries'),
    kpiGroundedSub: document.getElementById('kpi-grounded-sub'),
    kpiGroundingRate: document.getElementById('kpi-grounding-rate'),
    kpiAvgLatency: document.getElementById('kpi-avg-latency'),
    kpiSearchQueries: document.getElementById('kpi-search-queries'),
    kpiRateLimited: document.getElementById('kpi-rate-limited'),
    analyticsTopDocs: document.getElementById('analytics-top-docs'),
    analyticsDocsEmpty: document.getElementById('analytics-docs-empty'),

    // Document Summary Modal ("Analiza dokumentu")
    summaryModal: document.getElementById('summary-modal'),
    summaryModalTitle: document.getElementById('summary-modal-title'),
    summaryModalStats: document.getElementById('summary-modal-stats'),
    summaryModalClose: document.getElementById('summary-modal-close'),
    summaryModalContent: document.getElementById('summary-modal-content'),

    // Toasts
    toastStack: document.getElementById('toast-stack'),
  };

  /* ==========================================================================
     Safe DOM & Formatting Helpers (zero innerHTML usage)
     ========================================================================== */

  function createIcon(symbolId, extraClass) {
    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', extraClass ? 'icon ' + extraClass : 'icon');
    const use = document.createElementNS(SVG_NS, 'use');
    use.setAttribute('href', '#' + symbolId);
    svg.appendChild(use);
    return svg;
  }

  function formatBytes(bytes) {
    const num = Number(bytes) || 0;
    if (num < 1024) return num + ' B';
    if (num < 1024 * 1024) return (num / 1024).toFixed(1).replace('.', ',') + ' KB';
    return (num / (1024 * 1024)).toFixed(2).replace('.', ',') + ' MB';
  }

  function formatModeLabel(mode) {
    switch (mode) {
      case 'gemini':
        return 'Gemini API';
      case 'openai':
        return 'OpenAI API';
      case 'demo':
      default:
        return 'Tryb Demo';
    }
  }

  function formatScorePercent(score) {
    const clamped = Math.max(0, Math.min(1, Number(score) || 0));
    return Math.round(clamped * 100) + '%';
  }

  function formatSecondsShort(sec) {
    const s = Math.max(0, Math.ceil(Number(sec) || 0));
    if (s < 60) return s + ' s';
    const mins = Math.floor(s / 60);
    const rem = s % 60;
    return mins + ' min ' + String(rem).padStart(2, '0') + ' s';
  }

  function showToast(message, variant) {
    const toast = document.createElement('div');
    toast.className = 'toast' + (variant ? ' toast-' + variant : '');
    toast.setAttribute('role', variant === 'error' ? 'alert' : 'status');

    const iconName =
      variant === 'success'
        ? 'icon-check-circle'
        : variant === 'error' || variant === 'warning'
        ? 'icon-alert'
        : 'icon-sparkles';

    toast.appendChild(createIcon(iconName, 'icon-sm'));

    const text = document.createElement('span');
    text.textContent = String(message);
    toast.appendChild(text);

    els.toastStack.appendChild(toast);

    window.setTimeout(function () {
      if (toast.parentNode) {
        toast.parentNode.removeChild(toast);
      }
    }, 4600);
  }

  /**
   * Safely appends inline text with **bold** and [Document, str. X] citations
   * using ONLY text nodes and DOM elements (never innerHTML).
   */
  function appendFormattedInline(parentEl, lineText) {
    const tokenRegex = /(\*\*[^*]+\*\*|\[[^\]\n]{2,120}\])/g;
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(lineText)) !== null) {
      if (match.index > lastIndex) {
        parentEl.appendChild(document.createTextNode(lineText.slice(lastIndex, match.index)));
      }

      const token = match[0];
      if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
        const strong = document.createElement('strong');
        strong.textContent = token.slice(2, -2);
        parentEl.appendChild(strong);
      } else if (
        token.startsWith('[') &&
        token.endsWith(']') &&
        /(?:str\.?|strona|page|p\.)\s*\d+/i.test(token)
      ) {
        const pill = document.createElement('span');
        pill.className = 'inline-citation-pill';
        pill.textContent = token.slice(1, -1);
        parentEl.appendChild(pill);
      } else {
        parentEl.appendChild(document.createTextNode(token));
      }

      lastIndex = tokenRegex.lastIndex;
    }

    if (lastIndex < lineText.length) {
      parentEl.appendChild(document.createTextNode(lineText.slice(lastIndex)));
    }
  }

  /**
   * Renders multi-paragraph / bulleted assistant answers safely without innerHTML.
   */
  function renderFormattedAnswer(container, rawText) {
    container.replaceChildren();
    const text = String(rawText || '').trim();
    if (!text) {
      const p = document.createElement('p');
      p.textContent = 'Brak treści odpowiedzi.';
      container.appendChild(p);
      return;
    }

    const lines = text.split(/\r?\n/);
    let currentList = null;
    let currentListType = null;
    let paragraphLines = [];

    function flushParagraph() {
      if (!paragraphLines.length) return;
      const p = document.createElement('p');
      paragraphLines.forEach(function (line, idx) {
        if (idx > 0) {
          p.appendChild(document.createElement('br'));
        }
        appendFormattedInline(p, line);
      });
      container.appendChild(p);
      paragraphLines = [];
    }

    function flushList() {
      if (currentList) {
        container.appendChild(currentList);
        currentList = null;
        currentListType = null;
      }
    }

    lines.forEach(function (rawLine) {
      const trimmed = rawLine.trim();

      if (!trimmed) {
        flushParagraph();
        flushList();
        return;
      }

      const bulletMatch = trimmed.match(/^(?:[-*•])\s+(.+)$/);
      const orderedMatch = trimmed.match(/^\d+[.)]\s+(.+)$/);

      if (bulletMatch) {
        flushParagraph();
        if (currentListType !== 'ul') {
          flushList();
          currentList = document.createElement('ul');
          currentListType = 'ul';
        }
        const li = document.createElement('li');
        appendFormattedInline(li, bulletMatch[1]);
        currentList.appendChild(li);
      } else if (orderedMatch) {
        flushParagraph();
        if (currentListType !== 'ol') {
          flushList();
          currentList = document.createElement('ol');
          currentListType = 'ol';
        }
        const li = document.createElement('li');
        appendFormattedInline(li, orderedMatch[1]);
        currentList.appendChild(li);
      } else {
        flushList();
        paragraphLines.push(trimmed);
      }
    });

    flushParagraph();
    flushList();
  }

  /* ==========================================================================
     API Request Helpers
     ========================================================================== */

  async function parseJsonSafe(response) {
    try {
      return await response.json();
    } catch (_err) {
      return null;
    }
  }

  function extractErrorDetail(data, fallback) {
    if (!data) return fallback;
    if (typeof data.detail === 'string' && data.detail.trim()) return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      if (first && typeof first.msg === 'string') return first.msg;
    }
    if (typeof data.message === 'string' && data.message.trim()) return data.message;
    return fallback;
  }

  function buildAuthHeaders() {
    const headers = {};
    if (state.providerOverride && state.providerOverride !== 'default') {
      headers['X-LLM-Provider'] = state.providerOverride;
      if (
        (state.providerOverride === 'gemini' || state.providerOverride === 'openai') &&
        state.apiKey.trim()
      ) {
        headers['X-API-Key'] = state.apiKey.trim();
      }
    }
    return headers;
  }

  function hasDemoAdapter() {
    return Boolean(window.RagDemoAdapter && typeof window.RagDemoAdapter.handle === 'function');
  }

  /**
   * Unified API client:
   * - Always prefers the real FastAPI backend when available (state.backendMode === 'server').
   * - Automatically falls back to window.RagDemoAdapter on static hosts (e.g. GitHub Pages)
   *   when /api/status returns 404/405/non-JSON or fails to connect.
   */
  async function apiFetch(path, options) {
    const opts = options || {};
    const method = String(opts.method || 'GET').toUpperCase();
    const body = opts.body !== undefined ? opts.body : null;
    const headers = opts.headers || {};

    if (state.backendMode === 'browser_demo' && hasDemoAdapter()) {
      return window.RagDemoAdapter.handle(method, path, body, headers);
    }

    try {
      const response = await fetch(path, opts);
      if (
        state.backendMode === 'unknown' &&
        hasDemoAdapter() &&
        (response.status === 404 || response.status === 405)
      ) {
        state.backendMode = 'browser_demo';
        return window.RagDemoAdapter.handle(method, path, body, headers);
      }
      return response;
    } catch (err) {
      if (state.backendMode !== 'server' && hasDemoAdapter()) {
        state.backendMode = 'browser_demo';
        return window.RagDemoAdapter.handle(method, path, body, headers);
      }
      throw err;
    }
  }

  function applyStatusPayload(data) {
    if (!data || typeof data !== 'object') return;
    if (data.mode) state.serverMode = data.mode;
    if (data.model) state.serverModel = data.model;
    state.totalPages = Number(data.total_pages) || 0;
    state.totalChunks = Number(data.total_chunks) || 0;

    renderModeAndStatus();
    applyRateLimitData(data.rate_limit);
  }

  async function detectBackendAndLoadStatus() {
    if (state.backendMode === 'browser_demo' && hasDemoAdapter()) {
      const demoRes = await window.RagDemoAdapter.handle('GET', '/api/status', null, {});
      applyStatusPayload(await parseJsonSafe(demoRes));
      return;
    }

    try {
      const response = await fetch('/api/status', {
        headers: { Accept: 'application/json' },
      });
      const contentType = (response.headers && response.headers.get('content-type')) || '';
      if (response.ok && contentType.toLowerCase().indexOf('application/json') !== -1) {
        const data = await parseJsonSafe(response);
        if (data && typeof data.mode === 'string' && data.rate_limit) {
          state.backendMode = 'server';
          applyStatusPayload(data);
          return;
        }
      }
    } catch (_err) {
      // Static host or offline — fall through to browser demo adapter below
    }

    if (hasDemoAdapter()) {
      state.backendMode = 'browser_demo';
      const demoRes = await window.RagDemoAdapter.handle('GET', '/api/status', null, {});
      applyStatusPayload(await parseJsonSafe(demoRes));
    }
  }

  /* ==========================================================================
     Rate Limit & 429 Countdown Management
     ========================================================================== */

  function isRateLocked() {
    return Date.now() < state.lockoutUntilMs;
  }

  function applyRateLimitData(rl) {
    if (!rl || typeof rl !== 'object') return;
    if (typeof rl.limit_per_minute === 'number') state.rateLimit.limit_per_minute = rl.limit_per_minute;
    if (typeof rl.remaining_minute === 'number') state.rateLimit.remaining_minute = rl.remaining_minute;
    if (typeof rl.limit_per_day === 'number') state.rateLimit.limit_per_day = rl.limit_per_day;
    if (typeof rl.remaining_day === 'number') state.rateLimit.remaining_day = rl.remaining_day;
    if (typeof rl.reset_seconds === 'number') state.rateLimit.reset_seconds = rl.reset_seconds;

    if (
      state.rateLimit.remaining_minute <= 0 &&
      state.rateLimit.reset_seconds > 0 &&
      !isRateLocked()
    ) {
      startRateLockout(
        state.rateLimit.reset_seconds,
        'Osiągnięto limit zapytań na minutę. Odczekaj do odnowienia okna czasowego.'
      );
    }

    renderRateLimitUI();
  }

  function startRateLockout(retrySeconds, detailMessage) {
    const seconds = Math.max(1, Math.ceil(Number(retrySeconds) || 30));
    state.lockoutTotalSec = seconds;
    state.lockoutUntilMs = Date.now() + seconds * 1000;
    state.lockoutDetail =
      detailMessage ||
      'Przekroczono limit zapytań. Przycisk wysyłania zostanie automatycznie odblokowany po zakończeniu odliczania.';
    state.rateLimit.remaining_minute = 0;

    if (state.countdownIntervalId) {
      window.clearInterval(state.countdownIntervalId);
    }

    tickCountdown();
    state.countdownIntervalId = window.setInterval(tickCountdown, 250);
  }

  function tickCountdown() {
    const remainingMs = state.lockoutUntilMs - Date.now();
    if (remainingMs <= 0) {
      clearRateLockout(true);
      return;
    }

    const remainingSec = Math.ceil(remainingMs / 1000);
    const pct =
      state.lockoutTotalSec > 0
        ? Math.max(0, Math.min(100, (remainingMs / (state.lockoutTotalSec * 1000)) * 100))
        : 0;

    els.rateBanner.hidden = false;
    els.rateBanner.classList.remove('is-warning');
    els.rateAlertTitle.textContent = 'Przekroczono limit zapytań (HTTP 429)';
    els.rateAlertDesc.textContent = state.lockoutDetail;
    els.rateAlertCountdown.textContent = formatSecondsShort(remainingSec);
    els.rateAlertBarFill.style.width = pct.toFixed(1) + '%';

    updateSendControls();
    renderRateLimitUI();
  }

  function clearRateLockout(refreshFromServer) {
    if (state.countdownIntervalId) {
      window.clearInterval(state.countdownIntervalId);
      state.countdownIntervalId = null;
    }
    state.lockoutUntilMs = 0;
    state.lockoutTotalSec = 0;
    state.lockoutDetail = '';

    els.rateBanner.hidden = true;
    els.rateBanner.classList.remove('is-warning');
    updateSendControls();

    if (refreshFromServer) {
      showToast('Limit zapytań został odnowiony — możesz kontynuować.', 'success');
      fetchStatus();
    }
  }

  function setProgressLevel(fillEl, ratio) {
    const clamped = Math.max(0, Math.min(1, ratio));
    fillEl.style.width = Math.round(clamped * 100) + '%';
    fillEl.classList.remove('level-warn', 'level-blocked');
    if (clamped <= 0) {
      fillEl.classList.add('level-blocked');
    } else if (clamped <= 0.35) {
      fillEl.classList.add('level-warn');
    }
  }

  function renderRateLimitUI() {
    const rl = state.rateLimit;
    const minLimit = Math.max(1, rl.limit_per_minute || 10);
    const minRem = isRateLocked() ? 0 : Math.max(0, rl.remaining_minute);
    const dayLimit = Math.max(1, rl.limit_per_day || 100);
    const dayRem = Math.max(0, rl.remaining_day);

    const minRatio = minRem / minLimit;
    const dayRatio = dayRem / dayLimit;

    // Header badge
    els.headerRateText.textContent = 'Limit: ' + minRem + '/' + minLimit + ' na min.';
    setProgressLevel(els.headerRateFill, minRatio);

    els.headerRateBadge.classList.remove('state-warn', 'state-blocked');
    if (minRem <= 0 || isRateLocked()) {
      els.headerRateBadge.classList.add('state-blocked');
    } else if (minRatio <= 0.35) {
      els.headerRateBadge.classList.add('state-warn');
    }

    // Composer inline hint
    els.composerRateHint.textContent = 'Pozostało: ' + minRem + '/' + minLimit + ' na min.';

    // Drawer meters
    els.drawerRateMinute.textContent = minRem + ' / ' + minLimit + ' pozostało';
    setProgressLevel(els.drawerRateMinuteFill, minRatio);

    els.drawerRateDay.textContent = dayRem + ' / ' + dayLimit + ' pozostało';
    setProgressLevel(els.drawerRateDayFill, dayRatio);

    // Non-blocking low-quota warning banner when 1-2 requests left
    if (!isRateLocked()) {
      if (minRem > 0 && minRem <= 2 && minLimit > 2) {
        els.rateBanner.hidden = false;
        els.rateBanner.classList.add('is-warning');
        els.rateAlertTitle.textContent = 'Zbliżasz się do limitu zapytań';
        els.rateAlertDesc.textContent =
          'Pozostały jeszcze ' +
          minRem +
          ' z ' +
          minLimit +
          ' zapytań w bieżącej minucie (limit dzienny: ' +
          dayRem +
          '/' +
          dayLimit +
          ').';
        els.rateAlertCountdown.textContent = formatSecondsShort(rl.reset_seconds || 60);
        els.rateAlertBarFill.style.width = Math.round(minRatio * 100) + '%';
      } else {
        els.rateBanner.hidden = true;
        els.rateBanner.classList.remove('is-warning');
      }
    }
  }

  /* ==========================================================================
     Status, Mode & Settings Sync
     ========================================================================== */

  function renderModeAndStatus() {
    const activeProvider =
      state.providerOverride === 'default' ? state.serverMode : state.providerOverride;
    const isByok = state.providerOverride !== 'default';

    let label = formatModeLabel(activeProvider);
    if (isByok) {
      label += activeProvider === 'demo' ? ' (sesja)' : ' (BYOK)';
    }

    els.headerModeLabel.textContent = label;
    els.headerModePill.classList.remove('mode-demo', 'mode-gemini', 'mode-openai');
    els.headerModePill.classList.add(
      activeProvider === 'gemini'
        ? 'mode-gemini'
        : activeProvider === 'openai'
        ? 'mode-openai'
        : 'mode-demo'
    );

    // Drawer status fields
    els.drawerServerMode.textContent = formatModeLabel(state.serverMode);
    els.drawerServerModel.textContent = state.serverModel || '—';
    els.drawerTotalPages.textContent = String(state.totalPages);
    els.drawerTotalChunks.textContent = String(state.totalChunks);
  }

  function syncSettingsUI() {
    const needsKey = state.providerOverride === 'gemini' || state.providerOverride === 'openai';

    els.sidebarTopkRange.value = String(state.topK);
    els.sidebarTopkValue.textContent = String(state.topK);
    els.drawerTopkRange.value = String(state.topK);
    els.drawerTopkValue.textContent = String(state.topK);

    els.sidebarProviderSelect.value = state.providerOverride;
    els.drawerProviderSelect.value = state.providerOverride;

    els.sidebarApikeyGroup.hidden = !needsKey;
    els.drawerApikeyGroup.hidden = !needsKey;

    if (els.sidebarApikeyInput.value !== state.apiKey) {
      els.sidebarApikeyInput.value = state.apiKey;
    }
    if (els.drawerApikeyInput.value !== state.apiKey) {
      els.drawerApikeyInput.value = state.apiKey;
    }

    const keyPlaceholder =
      state.providerOverride === 'gemini'
        ? 'AIza... (klucz Google Gemini API)'
        : state.providerOverride === 'openai'
        ? 'sk-... (klucz OpenAI API)'
        : 'Wklej swój klucz API...';
    els.sidebarApikeyInput.placeholder = keyPlaceholder;
    els.drawerApikeyInput.placeholder = keyPlaceholder;

    renderModeAndStatus();
  }

  /* ==========================================================================
     Documents Rendering & Scope Selection
     ========================================================================== */

  function getEffectiveDocumentIds() {
    if (state.documents.length === 0) return [];
    if (state.selectedDocIds.size === state.documents.length) {
      return null; // All documents selected -> backend searches entire index
    }
    return Array.from(state.selectedDocIds);
  }

  function renderDocuments() {
    const docs = state.documents;
    els.documentsList.replaceChildren();

    els.sidebarStatsChip.textContent = docs.length + ' PDF';
    els.mobileDocCount.textContent = String(docs.length);

    const hasDocs = docs.length > 0;
    els.docsEmptyState.hidden = hasDocs;
    els.toggleAllDocsBtn.hidden = !hasDocs;

    if (hasDocs) {
      const allSelected = state.selectedDocIds.size === docs.length;
      els.toggleAllDocsBtn.textContent = allSelected ? 'Odznacz wszystko' : 'Zaznacz wszystko';

      if (allSelected) {
        els.docsScopeSummary.textContent = 'Zakres: wszystkie dokumenty (' + docs.length + ')';
        els.composerScopeText.textContent =
          'Przeszukiwanie wszystkich dokumentów (' + docs.length + ' PDF)';
        els.composerScopeIndicator.classList.remove('is-warning');
      } else if (state.selectedDocIds.size > 0) {
        els.docsScopeSummary.textContent =
          'Zakres: wybrane (' + state.selectedDocIds.size + ' z ' + docs.length + ')';
        els.composerScopeText.textContent =
          'Zakres filtrowany: ' + state.selectedDocIds.size + ' z ' + docs.length + ' dokumentów';
        els.composerScopeIndicator.classList.remove('is-warning');
      } else {
        els.docsScopeSummary.textContent = 'Nie zaznaczono dokumentów';
        els.composerScopeText.textContent = 'Zaznacz przynajmniej jeden dokument PDF w panelu bocznym';
        els.composerScopeIndicator.classList.add('is-warning');
      }
    } else {
      els.docsScopeSummary.textContent = 'Brak zaindeksowanych plików';
      els.composerScopeText.textContent = 'Wgraj plik PDF lub załaduj przykładową dokumentację';
      els.composerScopeIndicator.classList.add('is-warning');
    }

    docs.forEach(function (doc) {
      const isChecked = state.selectedDocIds.has(doc.id);
      const li = document.createElement('li');
      li.className = 'doc-item' + (isChecked ? ' is-selected' : '');

      const checkboxWrap = document.createElement('div');
      checkboxWrap.className = 'doc-checkbox-wrap';

      const checkboxId = 'doc-cb-' + doc.id;
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.className = 'doc-checkbox';
      checkbox.id = checkboxId;
      checkbox.checked = isChecked;
      checkbox.setAttribute('aria-label', 'Uwzględnij dokument ' + doc.filename);
      checkbox.addEventListener('change', function () {
        if (checkbox.checked) {
          state.selectedDocIds.add(doc.id);
        } else {
          state.selectedDocIds.delete(doc.id);
        }
        renderDocuments();
        updateSendControls();
        if (state.lastSearchQuery.length >= 2) {
          runDocumentSearch(state.lastSearchQuery);
        }
      });
      checkboxWrap.appendChild(checkbox);

      const info = document.createElement('div');
      info.className = 'doc-info';

      const nameLabel = document.createElement('label');
      nameLabel.className = 'doc-name';
      nameLabel.htmlFor = checkboxId;
      nameLabel.textContent = doc.filename;
      info.appendChild(nameLabel);

      const meta = document.createElement('div');
      meta.className = 'doc-meta';

      const pageBadge = document.createElement('span');
      pageBadge.className = 'meta-badge meta-badge-pages mono-num';
      pageBadge.textContent = (doc.page_count || 0) + ' str.';
      meta.appendChild(pageBadge);

      const sizeBadge = document.createElement('span');
      sizeBadge.className = 'meta-badge mono-num';
      sizeBadge.textContent = formatBytes(doc.size_bytes);
      meta.appendChild(sizeBadge);

      if (doc.is_sample) {
        const sampleBadge = document.createElement('span');
        sampleBadge.className = 'meta-badge meta-badge-sample';
        sampleBadge.textContent = 'Demo';
        meta.appendChild(sampleBadge);
      }

      info.appendChild(meta);

      const itemActionsRow = document.createElement('div');
      itemActionsRow.className = 'doc-item-actions-row';

      const previewBtn = document.createElement('button');
      previewBtn.type = 'button';
      previewBtn.className = 'doc-preview-btn';
      previewBtn.setAttribute('aria-label', 'Podgląd dokumentu ' + doc.filename);
      previewBtn.title = 'Otwórz podgląd strony 1';
      previewBtn.appendChild(createIcon('icon-book-open', 'icon-xs'));
      const previewLabel = document.createElement('span');
      previewLabel.textContent = 'Podgląd';
      previewBtn.appendChild(previewLabel);
      previewBtn.addEventListener('click', function () {
        closeMobileSidebar();
        openPageInspector(doc.id, 1, doc.filename, '');
      });

      const summaryBtn = document.createElement('button');
      summaryBtn.type = 'button';
      summaryBtn.className = 'doc-summary-btn';
      summaryBtn.setAttribute('aria-label', 'Podsumuj dokument ' + doc.filename);
      summaryBtn.title = 'Analiza dokumentu i kluczowe fakty';
      summaryBtn.appendChild(createIcon('icon-file-text', 'icon-xs'));
      const summaryLabel = document.createElement('span');
      summaryLabel.textContent = 'Podsumuj';
      summaryBtn.appendChild(summaryLabel);
      summaryBtn.addEventListener('click', function () {
        closeMobileSidebar();
        openSummaryModal(doc);
      });

      itemActionsRow.appendChild(previewBtn);
      itemActionsRow.appendChild(summaryBtn);
      info.appendChild(itemActionsRow);

      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.className = 'doc-delete-btn';
      deleteBtn.setAttribute('aria-label', 'Usuń dokument ' + doc.filename);
      deleteBtn.title = 'Usuń dokument z indeksu';
      deleteBtn.appendChild(createIcon('icon-trash', 'icon-sm'));
      deleteBtn.addEventListener('click', function () {
        handleDeleteDocument(doc, deleteBtn);
      });

      li.appendChild(checkboxWrap);
      li.appendChild(info);
      li.appendChild(deleteBtn);
      els.documentsList.appendChild(li);
    });

    updateSendControls();
  }

  /* ==========================================================================
     API Operations
     ========================================================================== */

  async function fetchStatus() {
    try {
      const response = await apiFetch('/api/status', {
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) return;
      const data = await parseJsonSafe(response);
      applyStatusPayload(data);
    } catch (_err) {
      // Quiet fallback; user will get explicit feedback if an action fails
    }
  }

  async function fetchDocuments(autoSelectNewIds) {
    try {
      const response = await apiFetch('/api/documents', {
        headers: { Accept: 'application/json' },
      });
      if (!response.ok) {
        throw new Error('Nie udało się pobrać listy dokumentów.');
      }
      const data = await parseJsonSafe(response);
      const docs = data && Array.isArray(data.documents) ? data.documents : [];

      const previousIds = new Set(state.documents.map(function (d) { return d.id; }));
      state.documents = docs;

      if (!state.hasInitializedSelection) {
        state.selectedDocIds = new Set(docs.map(function (d) { return d.id; }));
        state.hasInitializedSelection = true;
      } else {
        // Keep still-existing selected IDs
        const currentIds = new Set(docs.map(function (d) { return d.id; }));
        state.selectedDocIds.forEach(function (id) {
          if (!currentIds.has(id)) {
            state.selectedDocIds.delete(id);
          }
        });
        // Auto-select newly added docs when requested
        if (autoSelectNewIds) {
          docs.forEach(function (d) {
            if (!previousIds.has(d.id)) {
              state.selectedDocIds.add(d.id);
            }
          });
        }
      }

      renderDocuments();
    } catch (err) {
      showToast(err.message || 'Błąd połączenia podczas pobierania dokumentów.', 'error');
    }
  }

  async function handleFileUpload(file) {
    if (!file || state.isUploading) return;

    const lowerName = (file.name || '').toLowerCase();
    if (!lowerName.endsWith('.pdf')) {
      showToast('Obsługiwane są wyłącznie pliki w formacie PDF (.pdf).', 'error');
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      showToast('Plik przekracza maksymalny rozmiar 10 MB.', 'error');
      return;
    }
    if (file.size === 0) {
      showToast('Wybrany plik PDF jest pusty.', 'error');
      return;
    }

    state.isUploading = true;
    els.uploadProgress.hidden = false;
    els.uploadProgressLabel.textContent = 'Indeksowanie: ' + file.name;

    try {
      const formData = new FormData();
      formData.append('file', file, file.name);

      const response = await apiFetch('/api/documents/upload', {
        method: 'POST',
        body: formData,
      });

      const data = await parseJsonSafe(response);

      if (response.status === 429) {
        const retryAfter =
          (data && data.retry_after_seconds) ||
          Number(response.headers.get('Retry-After')) ||
          30;
        if (data && data.rate_limit) applyRateLimitData(data.rate_limit);
        startRateLockout(
          retryAfter,
          extractErrorDetail(data, 'Przekroczono limit zapytań podczas wgrywania pliku.')
        );
        showToast('Limit zapytań przekroczony (429). Odczekaj chwilę.', 'error');
        return;
      }

      if (response.status === 413) {
        showToast(
          extractErrorDetail(data, 'Plik PDF jest zbyt duży (maksymalnie 10 MB).'),
          'error'
        );
        return;
      }

      if (response.status === 400) {
        showToast(
          extractErrorDetail(data, 'Nieprawidłowy plik PDF lub brak czytelnego tekstu.'),
          'error'
        );
        return;
      }

      if (!response.ok) {
        showToast(
          extractErrorDetail(data, 'Nie udało się wgrać dokumentu PDF (kod ' + response.status + ').'),
          'error'
        );
        return;
      }

      if (data && data.document && data.document.id) {
        state.selectedDocIds.add(data.document.id);
      }

      await Promise.all([fetchDocuments(true), fetchStatus()]);

      const pageCount = data && data.document ? data.document.page_count : null;
      const successMsg =
        (data && data.message) ||
        'Zaindeksowano ' + file.name + (pageCount ? ' (' + pageCount + ' str.)' : '') + '.';
      showToast(successMsg, 'success');
    } catch (_err) {
      showToast('Błąd sieci podczas wgrywania pliku PDF.', 'error');
    } finally {
      state.isUploading = false;
      els.uploadProgress.hidden = true;
      els.fileInput.value = '';
    }
  }

  async function handleLoadSamples() {
    if (state.isLoadingSamples) return;
    state.isLoadingSamples = true;
    els.loadSamplesBtn.disabled = true;

    try {
      const response = await apiFetch('/api/documents/load-samples', {
        method: 'POST',
        headers: { Accept: 'application/json' },
      });
      const data = await parseJsonSafe(response);

      if (!response.ok) {
        showToast(
          extractErrorDetail(data, 'Nie udało się załadować przykładowych dokumentów.'),
          'error'
        );
        return;
      }

      await Promise.all([fetchDocuments(true), fetchStatus()]);

      const loadedCount = data && typeof data.loaded_count === 'number' ? data.loaded_count : 0;
      if (loadedCount > 0) {
        showToast('Załadowano przykładowe pliki PDF (' + loadedCount + ').', 'success');
      } else {
        showToast('Przykładowe dokumenty PDF są już obecne w indeksie.', 'success');
      }
    } catch (_err) {
      showToast('Błąd połączenia podczas ładowania przykładowych dokumentów.', 'error');
    } finally {
      state.isLoadingSamples = false;
      els.loadSamplesBtn.disabled = false;
    }
  }

  async function handleDeleteDocument(doc, triggerBtn) {
    if (triggerBtn) triggerBtn.disabled = true;

    try {
      const response = await apiFetch('/api/documents/' + encodeURIComponent(doc.id), {
        method: 'DELETE',
        headers: { Accept: 'application/json' },
      });
      const data = await parseJsonSafe(response);

      if (!response.ok) {
        showToast(extractErrorDetail(data, 'Nie udało się usunąć dokumentu.'), 'error');
        if (triggerBtn) triggerBtn.disabled = false;
        return;
      }

      state.selectedDocIds.delete(doc.id);
      await Promise.all([fetchDocuments(false), fetchStatus()]);
      showToast('Usunięto dokument: ' + doc.filename, 'success');
    } catch (_err) {
      showToast('Błąd sieci podczas usuwania dokumentu.', 'error');
      if (triggerBtn) triggerBtn.disabled = false;
    }
  }

  /* ==========================================================================
     Conversation Rendering (User Bubble + Structured AI Answer & Citations)
     ========================================================================== */

  function scrollToBottom() {
    window.requestAnimationFrame(function () {
      els.chatScroll.scrollTop = els.chatScroll.scrollHeight;
    });
  }

  function updateConversationVisibility() {
    const hasMessages = state.messageCount > 0;
    els.emptyState.hidden = hasMessages;
    els.conversationToolbar.hidden = !hasMessages;
    if (hasMessages) {
      const qLabel =
        state.messageCount === 1
          ? '1 pytanie w sesji'
          : state.messageCount < 5
          ? state.messageCount + ' pytania w sesji'
          : state.messageCount + ' pytań w sesji';
      els.conversationMeta.textContent = qLabel;
    }
  }

  function appendUserMessage(questionText) {
    const row = document.createElement('div');
    row.className = 'msg-row-user';

    const bubble = document.createElement('div');
    bubble.className = 'user-bubble';
    bubble.textContent = questionText;

    row.appendChild(bubble);
    els.messagesFeed.appendChild(row);
    scrollToBottom();
  }

  function appendLoadingCard() {
    const row = document.createElement('div');
    row.className = 'msg-row-assistant';

    const card = document.createElement('article');
    card.className = 'answer-card';
    card.setAttribute('aria-busy', 'true');

    const loading = document.createElement('div');
    loading.className = 'answer-loading';

    const spinner = document.createElement('span');
    spinner.className = 'spinner';
    spinner.setAttribute('aria-hidden', 'true');

    const label = document.createElement('span');
    label.textContent = 'Przeszukiwanie zaindeksowanych stron PDF i weryfikacja źródeł…';

    loading.appendChild(spinner);
    loading.appendChild(label);
    card.appendChild(loading);
    row.appendChild(card);
    els.messagesFeed.appendChild(row);
    scrollToBottom();

    return { row: row, card: card };
  }

  function buildCitationCard(citation, index, openByDefault, questionText) {
    const card = document.createElement('div');
    card.className = 'citation-card' + (openByDefault ? ' is-open' : '');

    const excerptPanelId =
      'citation-excerpt-' + Date.now() + '-' + index + '-' + Math.floor(Math.random() * 10000);

    const head = document.createElement('div');
    head.className = 'citation-head';

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'citation-trigger';
    trigger.setAttribute('aria-expanded', openByDefault ? 'true' : 'false');
    trigger.setAttribute('aria-controls', excerptPanelId);

    const left = document.createElement('div');
    left.className = 'citation-trigger-left';

    const pageBadge = document.createElement('span');
    pageBadge.className = 'page-bookmark-badge mono-num';
    pageBadge.appendChild(createIcon('icon-bookmark', 'icon-xs'));
    const pageText = document.createElement('span');
    pageText.textContent = 'Strona ' + (citation.page_number || '?');
    pageBadge.appendChild(pageText);

    const filenameEl = document.createElement('span');
    filenameEl.className = 'citation-filename';
    filenameEl.textContent = citation.filename || 'Dokument PDF';

    left.appendChild(pageBadge);
    left.appendChild(filenameEl);

    const right = document.createElement('div');
    right.className = 'citation-trigger-right';

    const scorePill = document.createElement('span');
    scorePill.className = 'score-pill mono-num';
    scorePill.textContent = 'Trafność ' + formatScorePercent(citation.score);

    const chevron = createIcon('icon-chevron', 'icon-sm citation-chevron');

    right.appendChild(scorePill);
    right.appendChild(chevron);

    trigger.appendChild(left);
    trigger.appendChild(right);

    const previewBtn = document.createElement('button');
    previewBtn.type = 'button';
    previewBtn.className = 'citation-preview-btn';
    previewBtn.appendChild(createIcon('icon-book-open', 'icon-xs'));
    const previewBtnLabel = document.createElement('span');
    previewBtnLabel.textContent = 'Podgląd strony ' + (citation.page_number || 1);
    previewBtn.appendChild(previewBtnLabel);
    previewBtn.addEventListener('click', function () {
      openPageInspector(
        citation.document_id,
        citation.page_number || 1,
        citation.filename || 'Dokument PDF',
        questionText || citation.excerpt || ''
      );
    });

    head.appendChild(trigger);
    head.appendChild(previewBtn);

    const excerptWrap = document.createElement('div');
    excerptWrap.className = 'citation-excerpt-wrap';
    excerptWrap.id = excerptPanelId;
    excerptWrap.hidden = !openByDefault;

    const excerptLabel = document.createElement('p');
    excerptLabel.className = 'citation-excerpt-label';
    const chunkSuffix =
      typeof citation.chunk_index === 'number'
        ? ' · fragment #' + (citation.chunk_index + 1)
        : '';
    excerptLabel.textContent =
      'Cytowany fragment z dokumentu (Strona ' + (citation.page_number || '?') + chunkSuffix + ')';

    const quote = document.createElement('blockquote');
    quote.className = 'citation-excerpt-quote';
    quote.textContent = citation.excerpt || 'Brak podglądu fragmentu.';

    excerptWrap.appendChild(excerptLabel);
    excerptWrap.appendChild(quote);

    trigger.addEventListener('click', function () {
      const willOpen = excerptWrap.hidden;
      excerptWrap.hidden = !willOpen;
      trigger.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      card.classList.toggle('is-open', willOpen);
    });

    card.appendChild(head);
    card.appendChild(excerptWrap);
    return card;
  }

  function formatCopyWithCitations(data) {
    const answerText = String((data && data.answer) || '').trim();
    const citations = Array.isArray(data && data.citations) ? data.citations : [];
    if (!citations.length) {
      return answerText;
    }
    const lines = [answerText, '', 'Źródła:'];
    citations.forEach(function (cit, idx) {
      lines.push(
        idx +
          1 +
          '. [' +
          (cit.filename || 'Dokument PDF') +
          ', str. ' +
          (cit.page_number || '?') +
          '] (trafność ' +
          formatScorePercent(cit.score) +
          ')'
      );
    });
    return lines.join('\n');
  }

  async function copyTextToClipboard(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(text);
      return true;
    }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } finally {
      document.body.removeChild(ta);
    }
    return ok;
  }

  function formatMetricsLabel(latencyMs, searchedChunks) {
    const parts = [];
    if (typeof latencyMs === 'number' && !Number.isNaN(latencyMs)) {
      const rounded = latencyMs < 10 ? latencyMs.toFixed(1).replace('.', ',') : String(Math.round(latencyMs));
      parts.push(rounded + ' ms');
    }
    if (typeof searchedChunks === 'number' && searchedChunks >= 0) {
      parts.push('przeszukano ' + searchedChunks + ' fragm.');
    }
    return parts.join(' · ');
  }

  function renderAnswerIntoCard(card, data, questionText) {
    card.replaceChildren();
    card.removeAttribute('aria-busy');
    card.classList.remove('is-error');

    // Header row with grounding badge + model badge + RAG metrics + copy button
    const header = document.createElement('div');
    header.className = 'answer-header';

    const badges = document.createElement('div');
    badges.className = 'answer-badges';

    const grounded = Boolean(data.found_in_documents);
    const groundingBadge = document.createElement('span');
    groundingBadge.className =
      'grounding-badge ' + (grounded ? 'is-grounded' : 'is-ungrounded');
    groundingBadge.appendChild(
      createIcon(grounded ? 'icon-check-circle' : 'icon-alert', 'icon-xs')
    );
    const groundingText = document.createElement('span');
    groundingText.textContent = grounded
      ? 'Potwierdzone w źródłach'
      : 'Brak informacji w dokumentach';
    groundingBadge.appendChild(groundingText);
    badges.appendChild(groundingBadge);

    const modelBadge = document.createElement('span');
    modelBadge.className = 'model-badge mono-num';
    const modeLabel = formatModeLabel(data.mode || state.serverMode);
    const modelLabel = data.model_used ? ' · ' + data.model_used : '';
    modelBadge.textContent = modeLabel + modelLabel;
    badges.appendChild(modelBadge);

    const metricsStr = formatMetricsLabel(data.latency_ms, data.searched_chunks);
    if (metricsStr) {
      const metricsBadge = document.createElement('span');
      metricsBadge.className = 'metrics-badge mono-num';
      metricsBadge.title = 'Czas wyszukiwania RAG i liczba przeszukanych fragmentów';
      metricsBadge.appendChild(createIcon('icon-activity', 'icon-xs'));
      const metricsText = document.createElement('span');
      metricsText.textContent = metricsStr;
      metricsBadge.appendChild(metricsText);
      badges.appendChild(metricsBadge);
    }

    const confLevel = String(data.confidence_level || '').toLowerCase();
    if (confLevel === 'high' || confLevel === 'medium' || confLevel === 'low') {
      const confBadge = document.createElement('span');
      confBadge.className = 'confidence-badge mono-num level-' + confLevel;
      const confLabelMap = {
        high: 'Wysoka pewność',
        medium: 'Średnia pewność',
        low: 'Niska pewność',
      };
      const confPct = Math.round(Math.max(0, Math.min(1, Number(data.confidence_score) || 0)) * 100);
      confBadge.title = 'Kalibrowany wskaźnik pewności odpowiedzi na podstawie trafności cytatów';
      confBadge.textContent = confLabelMap[confLevel] + ' · ' + confPct + '%';
      badges.appendChild(confBadge);
    }

    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'answer-copy-btn';
    copyBtn.appendChild(createIcon('icon-copy', 'icon-xs'));
    const copyLabel = document.createElement('span');
    copyLabel.textContent = 'Kopiuj z cytatami';
    copyBtn.appendChild(copyLabel);
    copyBtn.addEventListener('click', async function () {
      try {
        await copyTextToClipboard(formatCopyWithCitations(data));
        copyBtn.classList.add('is-copied');
        copyBtn.replaceChildren(createIcon('icon-check', 'icon-xs'));
        const doneSpan = document.createElement('span');
        doneSpan.textContent = 'Skopiowano!';
        copyBtn.appendChild(doneSpan);
        showToast('Skopiowano odpowiedź wraz ze źródłami.', 'success');
        window.setTimeout(function () {
          copyBtn.classList.remove('is-copied');
          copyBtn.replaceChildren(createIcon('icon-copy', 'icon-xs'));
          const resetSpan = document.createElement('span');
          resetSpan.textContent = 'Kopiuj z cytatami';
          copyBtn.appendChild(resetSpan);
        }, 2000);
      } catch (_err) {
        showToast('Nie udało się skopiować do schowka.', 'error');
      }
    });

    header.appendChild(badges);
    header.appendChild(copyBtn);
    card.appendChild(header);

    // Formatted answer body
    const body = document.createElement('div');
    body.className = 'answer-body';
    renderFormattedAnswer(body, data.answer);
    card.appendChild(body);

    // Interactive Citations Section
    const citations = Array.isArray(data.citations) ? data.citations : [];
    if (citations.length > 0) {
      const citationsSection = document.createElement('section');
      citationsSection.className = 'citations-section';
      citationsSection.setAttribute('aria-label', 'Źródła i numery stron');

      const citHeader = document.createElement('div');
      citHeader.className = 'citations-header';

      const citTitle = document.createElement('h3');
      citTitle.className = 'citations-title';
      citTitle.appendChild(createIcon('icon-doc', 'icon-sm'));
      const citTitleText = document.createElement('span');
      citTitleText.textContent = 'Źródła i numery stron (' + citations.length + ')';
      citTitle.appendChild(citTitleText);

      const citHint = document.createElement('span');
      citHint.className = 'citations-hint';
      citHint.textContent = 'Rozwiń cytat lub otwórz pełny podgląd strony';

      citHeader.appendChild(citTitle);
      citHeader.appendChild(citHint);
      citationsSection.appendChild(citHeader);

      const citList = document.createElement('div');
      citList.className = 'citations-list';
      citations.forEach(function (citation, idx) {
        citList.appendChild(buildCitationCard(citation, idx, idx === 0, questionText));
      });

      citationsSection.appendChild(citList);
      card.appendChild(citationsSection);
    }

    // Contextual Follow-Up Suggestions ("Zapytaj dalej:")
    const followups = Array.isArray(data.suggested_followups)
      ? data.suggested_followups.filter(function (q) {
          return typeof q === 'string' && q.trim().length > 0;
        })
      : [];
    if (followups.length > 0) {
      const followupsSection = document.createElement('section');
      followupsSection.className = 'followups-section';
      followupsSection.setAttribute('aria-label', 'Proponowane pytania uzupełniające');

      const followupsLabel = document.createElement('span');
      followupsLabel.className = 'followups-label';
      followupsLabel.textContent = 'Zapytaj dalej:';
      followupsSection.appendChild(followupsLabel);

      const followupsList = document.createElement('div');
      followupsList.className = 'followups-list';
      const disableNow = state.isSending || isRateLocked();

      followups.slice(0, 3).forEach(function (qText) {
        const pill = document.createElement('button');
        pill.type = 'button';
        pill.className = 'followup-pill';
        pill.disabled = disableNow;
        pill.appendChild(createIcon('icon-corner-down-right', 'icon-xs'));
        const span = document.createElement('span');
        span.textContent = qText;
        pill.appendChild(span);
        pill.addEventListener('click', function () {
          if (pill.disabled) return;
          submitQuestion(qText);
        });
        followupsList.appendChild(pill);
      });

      followupsSection.appendChild(followupsList);
      card.appendChild(followupsSection);
    }

    scrollToBottom();
  }

  function renderErrorIntoCard(card, title, detail) {
    card.replaceChildren();
    card.removeAttribute('aria-busy');
    card.classList.add('is-error');

    const header = document.createElement('div');
    header.className = 'answer-header';

    const badge = document.createElement('span');
    badge.className = 'grounding-badge is-ungrounded';
    badge.appendChild(createIcon('icon-alert', 'icon-xs'));
    const badgeText = document.createElement('span');
    badgeText.textContent = title;
    badge.appendChild(badgeText);
    header.appendChild(badge);
    card.appendChild(header);

    const body = document.createElement('div');
    body.className = 'answer-body';
    const p = document.createElement('p');
    p.textContent = detail;
    body.appendChild(p);
    card.appendChild(body);

    scrollToBottom();
  }

  /* ==========================================================================
     Ask Question Flow
     ========================================================================== */

  function setQueryMode(mode) {
    const resolved = mode === 'compare' ? 'compare' : 'ask';
    state.queryMode = resolved;
    const isCompare = resolved === 'compare';

    if (els.modeAskBtn) {
      els.modeAskBtn.classList.toggle('is-active', !isCompare);
      els.modeAskBtn.setAttribute('aria-pressed', !isCompare ? 'true' : 'false');
    }
    if (els.modeCompareBtn) {
      els.modeCompareBtn.classList.toggle('is-active', isCompare);
      els.modeCompareBtn.setAttribute('aria-pressed', isCompare ? 'true' : 'false');
    }

    els.questionInput.placeholder = isCompare
      ? 'Wpisz temat do porównania między dokumentami, np. bezpieczeństwo, SLA, terminy…'
      : 'Zadaj pytanie o zawartość dokumentów PDF… (Enter — wyślij, Shift+Enter — nowa linia)';

    updateSendControls();
  }

  function formatCopyComparison(data) {
    const q = String((data && data.question) || '').trim();
    const items = Array.isArray(data && data.items) ? data.items : [];
    const lines = ['Porównanie dokumentów: ' + q, ''];
    items.forEach(function (item, idx) {
      const status = item.found
        ? 'Znaleziono (pewność ' + formatScorePercent(item.confidence_score) + ')'
        : 'Brak wzmianki';
      lines.push(idx + 1 + '. ' + (item.filename || 'Dokument PDF') + ' — ' + status);
      if (item.summary) {
        lines.push('   ' + String(item.summary).replace(/\r?\n/g, '\n   '));
      }
      if (Array.isArray(item.citations) && item.citations.length) {
        const pages = item.citations
          .map(function (c) {
            return 'str. ' + (c.page_number || '?');
          })
          .join(', ');
        lines.push('   Źródła: ' + pages);
      }
      lines.push('');
    });
    return lines.join('\n').trim();
  }

  function renderCompareIntoCard(card, data, questionText) {
    card.replaceChildren();
    card.removeAttribute('aria-busy');
    card.classList.remove('is-error');

    const comparedCount = Number(data.compared_count) || 0;
    const matchedDocs = Number(data.matched_documents) || 0;
    const latencyStr =
      typeof data.latency_ms === 'number'
        ? (data.latency_ms < 10
            ? data.latency_ms.toFixed(1).replace('.', ',')
            : String(Math.round(data.latency_ms))) + ' ms'
        : '';

    const header = document.createElement('div');
    header.className = 'answer-header';

    const badges = document.createElement('div');
    badges.className = 'answer-badges';

    const statusBadge = document.createElement('span');
    statusBadge.className =
      'grounding-badge ' + (matchedDocs > 0 ? 'is-grounded' : 'is-ungrounded');
    statusBadge.appendChild(createIcon('icon-columns', 'icon-xs'));
    const statusText = document.createElement('span');
    const docWord =
      comparedCount === 1 ? 'dokument' : comparedCount >= 2 && comparedCount <= 4 ? 'dokumenty' : 'dokumentów';
    statusText.textContent =
      'Porównano ' + comparedCount + ' ' + docWord + ' · znaleziono w ' + matchedDocs;
    statusBadge.appendChild(statusText);
    badges.appendChild(statusBadge);

    if (latencyStr) {
      const metricsBadge = document.createElement('span');
      metricsBadge.className = 'metrics-badge mono-num';
      metricsBadge.appendChild(createIcon('icon-activity', 'icon-xs'));
      const mSpan = document.createElement('span');
      mSpan.textContent = latencyStr;
      metricsBadge.appendChild(mSpan);
      badges.appendChild(metricsBadge);
    }

    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'answer-copy-btn';
    copyBtn.appendChild(createIcon('icon-copy', 'icon-xs'));
    const copyLabel = document.createElement('span');
    copyLabel.textContent = 'Kopiuj porównanie';
    copyBtn.appendChild(copyLabel);
    copyBtn.addEventListener('click', async function () {
      try {
        await copyTextToClipboard(formatCopyComparison(data));
        copyBtn.classList.add('is-copied');
        copyBtn.replaceChildren(createIcon('icon-check', 'icon-xs'));
        const doneSpan = document.createElement('span');
        doneSpan.textContent = 'Skopiowano!';
        copyBtn.appendChild(doneSpan);
        showToast('Skopiowano porównanie dokumentów.', 'success');
        window.setTimeout(function () {
          copyBtn.classList.remove('is-copied');
          copyBtn.replaceChildren(createIcon('icon-copy', 'icon-xs'));
          const resetSpan = document.createElement('span');
          resetSpan.textContent = 'Kopiuj porównanie';
          copyBtn.appendChild(resetSpan);
        }, 2000);
      } catch (_err) {
        showToast('Nie udało się skopiować porównania.', 'error');
      }
    });

    header.appendChild(badges);
    header.appendChild(copyBtn);
    card.appendChild(header);

    const items = Array.isArray(data.items) ? data.items : [];
    if (!items.length) {
      const emptyBody = document.createElement('div');
      emptyBody.className = 'answer-body';
      const p = document.createElement('p');
      p.textContent = 'Brak dokumentów do porównania.';
      emptyBody.appendChild(p);
      card.appendChild(emptyBody);
      scrollToBottom();
      return;
    }

    const grid = document.createElement('div');
    grid.className = 'compare-grid';

    items.forEach(function (item) {
      const cell = document.createElement('section');
      cell.className = 'compare-doc-item ' + (item.found ? 'is-matched' : 'is-unmatched');

      const head = document.createElement('div');
      head.className = 'compare-doc-head';

      const title = document.createElement('h3');
      title.className = 'compare-doc-title';
      title.textContent = item.filename || 'Dokument PDF';

      const badgeWrap = document.createElement('div');
      badgeWrap.className = 'compare-doc-badges';

      const foundBadge = document.createElement('span');
      foundBadge.className =
        'grounding-badge ' + (item.found ? 'is-grounded' : 'is-ungrounded');
      foundBadge.textContent = item.found ? 'Znaleziono' : 'Brak wzmianki';
      badgeWrap.appendChild(foundBadge);

      const level = String(item.confidence_level || '').toLowerCase();
      if (item.found && (level === 'high' || level === 'medium' || level === 'low')) {
        const conf = document.createElement('span');
        conf.className = 'confidence-badge mono-num level-' + level;
        conf.textContent = 'Pewność ' + formatScorePercent(item.confidence_score);
        badgeWrap.appendChild(conf);
      }

      head.appendChild(title);
      head.appendChild(badgeWrap);
      cell.appendChild(head);

      const summaryDiv = document.createElement('div');
      summaryDiv.className = 'compare-doc-summary';
      renderFormattedAnswer(summaryDiv, item.summary || 'Brak wzmianki w tym dokumencie.');
      cell.appendChild(summaryDiv);

      const cites = Array.isArray(item.citations) ? item.citations : [];
      if (cites.length > 0) {
        const citesWrap = document.createElement('div');
        citesWrap.className = 'compare-doc-citations';
        const seenPages = new Set();
        cites.forEach(function (cit) {
          const pNum = cit.page_number || 1;
          if (seenPages.has(pNum)) return;
          seenPages.add(pNum);

          const chip = document.createElement('button');
          chip.type = 'button';
          chip.className = 'compare-cite-chip mono-num';
          chip.appendChild(createIcon('icon-book-open', 'icon-xs'));
          const span = document.createElement('span');
          span.textContent = 'Podgląd strony ' + pNum;
          chip.appendChild(span);
          chip.addEventListener('click', function () {
            openPageInspector(
              cit.document_id || item.document_id,
              pNum,
              cit.filename || item.filename,
              questionText || cit.excerpt || ''
            );
          });
          citesWrap.appendChild(chip);
        });
        cell.appendChild(citesWrap);
      }

      grid.appendChild(cell);
    });

    card.appendChild(grid);
    scrollToBottom();
  }

  async function submitComparison(question) {
    state.isSending = true;
    state.messageCount += 1;
    updateConversationVisibility();

    els.questionInput.value = '';
    autoResizeTextarea();

    appendUserMessage('Porównanie dokumentów: ' + question);
    const loadingHandle = appendLoadingCard();

    try {
      const response = await apiFetch('/api/compare', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          question: question,
          document_ids: getEffectiveDocumentIds(),
          top_k_per_doc: 2,
        }),
      });

      const data = await parseJsonSafe(response);

      if (response.status === 429) {
        const retryAfter =
          (data && data.retry_after_seconds) ||
          Number(response.headers.get('Retry-After')) ||
          30;
        const detail = extractErrorDetail(
          data,
          'Osiągnięto limit zapytań na minutę. Odczekaj do zakończenia odliczania.'
        );
        if (data && data.rate_limit) {
          applyRateLimitData(data.rate_limit);
        }
        startRateLockout(retryAfter, detail);
        renderErrorIntoCard(
          loadingHandle.card,
          'Limit zapytań (HTTP 429)',
          detail + ' Możesz ponowić porównanie za ' + formatSecondsShort(retryAfter) + '.'
        );
        els.questionInput.value = question;
        autoResizeTextarea();
        return;
      }

      if (!response.ok) {
        const errDetail = extractErrorDetail(
          data,
          'Nie udało się porównać dokumentów (HTTP ' + response.status + ').'
        );
        renderErrorIntoCard(loadingHandle.card, 'Błąd porównania dokumentów', errDetail);
        showToast(errDetail, 'error');
        return;
      }

      const compareData = data || {};
      if (compareData.rate_limit) {
        applyRateLimitData(compareData.rate_limit);
      }

      state.conversation.push({
        type: 'compare',
        timestamp: new Date(),
        question: question,
        latency_ms: compareData.latency_ms,
        compared_count: Number(compareData.compared_count) || 0,
        matched_documents: Number(compareData.matched_documents) || 0,
        items: Array.isArray(compareData.items) ? compareData.items : [],
      });
      updateExportButton();
      renderCompareIntoCard(loadingHandle.card, compareData, question);
    } catch (_err) {
      renderErrorIntoCard(
        loadingHandle.card,
        'Błąd połączenia',
        'Nie udało się połączyć z serwerem aplikacji podczas porównywania dokumentów.'
      );
      showToast('Błąd sieci podczas porównywania dokumentów.', 'error');
    } finally {
      state.isSending = false;
      updateSendControls();
    }
  }

  function updateSendControls() {
    const locked = isRateLocked();
    const text = els.questionInput.value.trim();
    const hasSelectedDocs = state.documents.length > 0 && state.selectedDocIds.size > 0;

    if (locked) {
      const remSec = Math.max(1, Math.ceil((state.lockoutUntilMs - Date.now()) / 1000));
      els.sendBtn.disabled = true;
      els.sendBtnLabel.textContent = 'Odczekaj ' + remSec + ' s';
    } else if (state.isSending) {
      els.sendBtn.disabled = true;
      els.sendBtnLabel.textContent =
        state.queryMode === 'compare' ? 'Porównywanie…' : 'Analizowanie…';
    } else {
      els.sendBtn.disabled = text.length < MIN_QUESTION_LEN || !hasSelectedDocs;
      els.sendBtnLabel.textContent = state.queryMode === 'compare' ? 'Porównaj' : 'Wyślij';
    }

    // Disable sample prompt cards & follow-up suggestion pills while locked or sending
    const promptBtns = els.samplePromptsGrid.querySelectorAll('.prompt-card');
    promptBtns.forEach(function (btn) {
      btn.disabled = locked || state.isSending;
    });
    const followupBtns = els.messagesFeed.querySelectorAll('.followup-pill');
    followupBtns.forEach(function (btn) {
      btn.disabled = locked || state.isSending;
    });
  }

  function autoResizeTextarea() {
    els.questionInput.style.height = 'auto';
    els.questionInput.style.height = Math.min(els.questionInput.scrollHeight, 150) + 'px';

    const len = els.questionInput.value.length;
    els.charCounter.textContent = len + ' / ' + MAX_QUESTION_LEN;
    els.charCounter.classList.toggle('is-near-limit', len >= 850);
    updateSendControls();
  }

  async function submitQuestion(rawQuestion) {
    const question = String(rawQuestion || '').trim();
    if (state.isSending) return;

    if (isRateLocked()) {
      showToast('Limit zapytań aktywny — poczekaj na zakończenie odliczania.', 'warning');
      return;
    }

    if (question.length < MIN_QUESTION_LEN) {
      showToast('Wpisz dłuższe pytanie (co najmniej 2 znaki).', 'warning');
      return;
    }

    if (question.length > MAX_QUESTION_LEN) {
      showToast('Pytanie może mieć maksymalnie 1000 znaków.', 'warning');
      return;
    }

    if (state.documents.length === 0) {
      showToast('Najpierw wgraj plik PDF lub kliknij „Załaduj przykładowe PDF”.', 'warning');
      return;
    }

    if (state.selectedDocIds.size === 0) {
      showToast('Zaznacz przynajmniej jeden dokument PDF w panelu bocznym.', 'warning');
      return;
    }

    if (state.queryMode === 'compare') {
      await submitComparison(question);
      return;
    }

    if (
      (state.providerOverride === 'gemini' || state.providerOverride === 'openai') &&
      !state.apiKey.trim()
    ) {
      showToast(
        'Podaj klucz API w Ustawieniach API lub przełącz dostawcę na Tryb Demo / Domyślny serwera.',
        'warning'
      );
      openApiDrawer();
      els.drawerApikeyInput.focus();
      return;
    }

    state.isSending = true;
    state.messageCount += 1;
    updateConversationVisibility();

    els.questionInput.value = '';
    autoResizeTextarea();

    appendUserMessage(question);
    const loadingHandle = appendLoadingCard();

    try {
      const headers = Object.assign(
        {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        buildAuthHeaders()
      );

      const payload = {
        question: question,
        document_ids: getEffectiveDocumentIds(),
        top_k: state.topK,
      };

      const response = await apiFetch('/api/ask', {
        method: 'POST',
        headers: headers,
        body: JSON.stringify(payload),
      });

      const data = await parseJsonSafe(response);

      if (response.status === 429) {
        const retryAfter =
          (data && data.retry_after_seconds) ||
          Number(response.headers.get('Retry-After')) ||
          30;
        const detail = extractErrorDetail(
          data,
          'Osiągnięto limit zapytań na minutę. Odczekaj do zakończenia odliczania.'
        );
        if (data && data.rate_limit) {
          applyRateLimitData(data.rate_limit);
        }
        startRateLockout(retryAfter, detail);
        renderErrorIntoCard(
          loadingHandle.card,
          'Limit zapytań (HTTP 429)',
          detail + ' Możesz ponowić pytanie za ' + formatSecondsShort(retryAfter) + '.'
        );
        // Restore question into input so user does not lose their typing
        els.questionInput.value = question;
        autoResizeTextarea();
        return;
      }

      if (!response.ok) {
        const errDetail = extractErrorDetail(
          data,
          'Nie udało się uzyskać odpowiedzi (HTTP ' + response.status + ').'
        );
        renderErrorIntoCard(loadingHandle.card, 'Błąd przetwarzania zapytania', errDetail);
        showToast(errDetail, 'error');
        return;
      }

      if (data && data.rate_limit) {
        applyRateLimitData(data.rate_limit);
      }
      const answerData = data || {};
      state.conversation.push({
        timestamp: new Date(),
        question: question,
        answer: String(answerData.answer || ''),
        citations: Array.isArray(answerData.citations) ? answerData.citations : [],
        found_in_documents: Boolean(answerData.found_in_documents),
        mode: answerData.mode || state.serverMode,
        model_used: answerData.model_used || state.serverModel,
        latency_ms: answerData.latency_ms,
        searched_chunks: answerData.searched_chunks,
      });
      updateExportButton();
      renderAnswerIntoCard(loadingHandle.card, answerData, question);
    } catch (_err) {
      renderErrorIntoCard(
        loadingHandle.card,
        'Błąd połączenia',
        'Nie udało się połączyć z serwerem aplikacji. Sprawdź połączenie i spróbuj ponownie.'
      );
      showToast('Błąd sieci podczas wysyłania pytania.', 'error');
    } finally {
      state.isSending = false;
      updateSendControls();
    }
  }

  /* ==========================================================================
     Theme Switcher (Light / Dark — strictly in memory, zero persistent storage)
     ========================================================================== */

  function applyTheme(theme) {
    const resolved = theme === 'dark' ? 'dark' : 'light';
    state.theme = resolved;
    document.documentElement.dataset.theme = resolved;
    if (els.themeToggleBtn) {
      const isDark = resolved === 'dark';
      els.themeToggleBtn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
      els.themeToggleBtn.setAttribute(
        'aria-label',
        isDark ? 'Przełącz na motyw jasny' : 'Przełącz na motyw ciemny'
      );
      els.themeToggleBtn.title = isDark ? 'Przełącz na motyw jasny' : 'Przełącz na motyw ciemny';
    }
  }

  function initTheme() {
    const prefersDark =
      window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    applyTheme(prefersDark ? 'dark' : 'light');
  }

  function toggleTheme() {
    applyTheme(state.theme === 'dark' ? 'light' : 'dark');
  }

  /* ==========================================================================
     Markdown Conversation Export (.md)
     ========================================================================== */

  function updateExportButton() {
    if (els.exportMdBtn) {
      els.exportMdBtn.disabled = state.conversation.length === 0;
    }
  }

  function formatDateStamp(date) {
    const d = date instanceof Date ? date : new Date();
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return yyyy + '-' + mm + '-' + dd;
  }

  function formatTimeStamp(date) {
    const d = date instanceof Date ? date : new Date();
    return (
      String(d.getHours()).padStart(2, '0') +
      ':' +
      String(d.getMinutes()).padStart(2, '0') +
      ':' +
      String(d.getSeconds()).padStart(2, '0')
    );
  }

  function buildConversationMarkdown() {
    const now = new Date();
    const lines = [
      '# Raport sesji Q&A — Asystent Dokumentacji PDF (RAG)',
      '',
      '- **Data eksportu:** ' + formatDateStamp(now) + ' ' + formatTimeStamp(now),
      '- **Liczba pytań:** ' + state.conversation.length,
      '- **Zaindeksowane dokumenty:** ' +
        (state.documents.length
          ? state.documents
              .map(function (d) {
                return d.filename + ' (' + (d.page_count || 0) + ' str.)';
              })
              .join(', ')
          : 'brak'),
      '',
      '---',
      '',
    ];

    state.conversation.forEach(function (entry, idx) {
      if (entry.type === 'compare') {
        lines.push(
          '## Porównanie ' + (idx + 1) + ' (' + formatTimeStamp(entry.timestamp) + ')'
        );
        lines.push('');
        lines.push('**Temat porównania:** ' + entry.question);
        lines.push('');
        lines.push(
          '- **Porównano dokumentów:** ' +
            entry.compared_count +
            ' (znaleziono w ' +
            entry.matched_documents +
            ')' +
            (typeof entry.latency_ms === 'number'
              ? ' · ' + Math.round(entry.latency_ms) + ' ms'
              : '')
        );
        lines.push('');
        (entry.items || []).forEach(function (item) {
          const conf = item.found
            ? 'Znaleziono — pewność ' + formatScorePercent(item.confidence_score)
            : 'Brak wzmianki';
          lines.push('### ' + (item.filename || 'Dokument PDF') + ' (' + conf + ')');
          lines.push('');
          lines.push(item.summary || '_Brak wzmianki w tym dokumencie._');
          lines.push('');
          if (item.citations && item.citations.length > 0) {
            item.citations.forEach(function (cit) {
              lines.push(
                '- **[' +
                  (cit.filename || item.filename || 'Dokument PDF') +
                  ', str. ' +
                  (cit.page_number || '?') +
                  ']** — trafność ' +
                  formatScorePercent(cit.score)
              );
            });
            lines.push('');
          }
        });
        lines.push('---');
        lines.push('');
        return;
      }

      lines.push('## Pytanie ' + (idx + 1) + ' (' + formatTimeStamp(entry.timestamp) + ')');
      lines.push('');
      lines.push('**Pytanie:** ' + entry.question);
      lines.push('');
      lines.push(
        '- **Status weryfikacji:** ' +
          (entry.found_in_documents ? 'Potwierdzone w źródłach' : 'Brak informacji w dokumentach')
      );
      const metricsStr = formatMetricsLabel(entry.latency_ms, entry.searched_chunks);
      lines.push(
        '- **Model:** ' +
          formatModeLabel(entry.mode) +
          (entry.model_used ? ' (' + entry.model_used + ')' : '') +
          (metricsStr ? ' · ' + metricsStr : '')
      );
      lines.push('');
      lines.push('### Odpowiedź');
      lines.push('');
      lines.push(entry.answer || '_Brak treści odpowiedzi._');
      lines.push('');

      if (entry.citations && entry.citations.length > 0) {
        lines.push('### Źródła i cytaty');
        lines.push('');
        entry.citations.forEach(function (cit, cIdx) {
          lines.push(
            cIdx +
              1 +
              '. **[' +
              (cit.filename || 'Dokument PDF') +
              ', str. ' +
              (cit.page_number || '?') +
              ']** — trafność ' +
              formatScorePercent(cit.score)
          );
          if (cit.excerpt) {
            const quoted = String(cit.excerpt)
              .trim()
              .split(/\r?\n/)
              .map(function (ln) {
                return '   > ' + ln;
              })
              .join('\n');
            lines.push(quoted);
          }
        });
        lines.push('');
      }

      lines.push('---');
      lines.push('');
    });

    return lines.join('\n');
  }

  function exportConversationMarkdown() {
    if (!state.conversation.length) {
      showToast('Brak pytań do wyeksportowania.', 'warning');
      return;
    }

    const mdContent = buildConversationMarkdown();
    const filename = 'raport-rag-' + formatDateStamp(new Date()) + '.md';
    const blob = new Blob([mdContent], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);

    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    window.setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1000);

    showToast('Wyeksportowano raport: ' + filename, 'success');
  }

  /* ==========================================================================
     Full Page Inspector Modal + Safe DOM <mark> Highlighting
     ========================================================================== */

  const HIGHLIGHT_FOLD_MAP = {
    'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
    'Ą': 'a', 'Ć': 'c', 'Ę': 'e', 'Ł': 'l', 'Ń': 'n', 'Ó': 'o', 'Ś': 's', 'Ź': 'z', 'Ż': 'z',
  };

  const HIGHLIGHT_STOPWORDS = new Set([
    'czy', 'jest', 'jak', 'jaki', 'jaka', 'jakie', 'jakich', 'jakim', 'ile', 'przy',
    'dla', 'oraz', 'lub', 'albo', 'nie', 'sie', 'ten', 'tym', 'tego', 'tej', 'tych',
    'przez', 'nad', 'pod', 'bez', 'jako', 'gdzie', 'kiedy', 'kto', 'maja', 'mozna',
    'moze', 'byc', 'ktory', 'ktora', 'ktore', 'ktorych', 'wszystkie', 'zostac',
    'bedzie', 'przysluguje', 'dotyczy', 'dziala', 'wynosi', 'obowiazuja', 'czasie',
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'what', 'when', 'how',
  ]);

  function foldPolishForHighlight(text) {
    return String(text || '')
      .replace(/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/g, function (ch) {
        return HIGHLIGHT_FOLD_MAP[ch] || ch;
      })
      .toLowerCase();
  }

  function extractHighlightTerms(sourceText) {
    const folded = foldPolishForHighlight(sourceText);
    const raw = folded.match(/[a-z0-9]+/g) || [];
    const terms = [];
    const seen = new Set();
    raw.forEach(function (tok) {
      if (tok.length < 3 || HIGHLIGHT_STOPWORDS.has(tok)) return;
      if (seen.has(tok)) return;
      seen.add(tok);
      terms.push(tok);
    });
    return terms.slice(0, 14);
  }

  function wordMatchesHighlightTerms(wordFolded, terms) {
    if (!wordFolded || wordFolded.length < 3) return false;
    for (let i = 0; i < terms.length; i += 1) {
      const term = terms[i];
      if (wordFolded === term) return true;
      if (term.length >= 5 && wordFolded.length >= 5) {
        const prefixLen = Math.min(5, term.length - 1, wordFolded.length - 1);
        if (prefixLen >= 4 && wordFolded.slice(0, prefixLen) === term.slice(0, prefixLen)) {
          return true;
        }
      }
    }
    return false;
  }

  /**
   * Renders full page text into container using strictly createTextNode & createElement('mark').
   */
  function renderHighlightedPageText(container, pageText, highlightTerms) {
    container.replaceChildren();
    const text = String(pageText || '');
    if (!text.trim()) {
      const emptyP = document.createElement('p');
      emptyP.textContent = 'Brak tekstu do wyświetlenia na tej stronie.';
      container.appendChild(emptyP);
      return 0;
    }

    if (!highlightTerms || !highlightTerms.length) {
      container.appendChild(document.createTextNode(text));
      return 0;
    }

    const fragment = document.createDocumentFragment();
    const wordRe = /[A-Za-z0-9ĄĆĘŁŃÓŚŹŻąćęłńóśźż]+/g;
    let lastIndex = 0;
    let matchCount = 0;
    let match;

    while ((match = wordRe.exec(text)) !== null) {
      if (match.index > lastIndex) {
        fragment.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const originalWord = match[0];
      const foldedWord = foldPolishForHighlight(originalWord);
      if (wordMatchesHighlightTerms(foldedWord, highlightTerms)) {
        const mark = document.createElement('mark');
        mark.className = 'inspector-mark';
        mark.textContent = originalWord;
        fragment.appendChild(mark);
        matchCount += 1;
      } else {
        fragment.appendChild(document.createTextNode(originalWord));
      }
      lastIndex = wordRe.lastIndex;
    }

    if (lastIndex < text.length) {
      fragment.appendChild(document.createTextNode(text.slice(lastIndex)));
    }

    container.appendChild(fragment);
    return matchCount;
  }

  function updateInspectorNavControls() {
    const p = state.inspector.pageNumber;
    const total = Math.max(1, state.inspector.totalPages);
    els.pageModalTitle.textContent = state.inspector.filename || 'Podgląd dokumentu';
    els.pageModalCounter.textContent = 'Strona ' + p + ' z ' + total;
    els.pageModalFooterCounter.textContent = 'Strona ' + p + ' / ' + total;
    els.pageModalPrev.disabled = p <= 1;
    els.pageModalNext.disabled = p >= total;
  }

  async function loadInspectorPage(pageNumber) {
    const docId = state.inspector.documentId;
    if (!docId) return;

    state.inspector.pageNumber = pageNumber;
    updateInspectorNavControls();
    els.pageModalHighlightBar.hidden = true;

    // Show loading indicator cleanly via DOM API
    els.pageModalContent.replaceChildren();
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'page-paper-loading';
    const spinner = document.createElement('span');
    spinner.className = 'spinner';
    spinner.setAttribute('aria-hidden', 'true');
    const loadingText = document.createElement('span');
    loadingText.textContent = 'Wczytywanie treści strony ' + pageNumber + '…';
    loadingDiv.appendChild(spinner);
    loadingDiv.appendChild(loadingText);
    els.pageModalContent.appendChild(loadingDiv);

    try {
      const response = await apiFetch(
        '/api/documents/' + encodeURIComponent(docId) + '/pages/' + encodeURIComponent(pageNumber),
        { headers: { Accept: 'application/json' } }
      );
      const data = await parseJsonSafe(response);

      if (!response.ok || !data) {
        els.pageModalContent.replaceChildren();
        const errDiv = document.createElement('div');
        errDiv.className = 'page-paper-error';
        errDiv.textContent = extractErrorDetail(
          data,
          'Nie udało się wczytać treści strony ' + pageNumber + '.'
        );
        els.pageModalContent.appendChild(errDiv);
        return;
      }

      state.inspector.filename = data.filename || state.inspector.filename;
      state.inspector.pageNumber = Number(data.page_number) || pageNumber;
      state.inspector.totalPages = Number(data.total_pages) || state.inspector.totalPages;
      updateInspectorNavControls();

      const matchCount = renderHighlightedPageText(
        els.pageModalContent,
        data.text || '',
        state.inspector.highlightTerms
      );

      if (matchCount > 0) {
        els.pageModalHighlightBar.hidden = false;
        els.pageModalHighlightText.textContent =
          'Podświetlono dopasowane terminy z zapytania (' + matchCount + ' trafień na stronie)';
        const firstMark = els.pageModalContent.querySelector('mark.inspector-mark');
        if (firstMark && typeof firstMark.scrollIntoView === 'function') {
          window.requestAnimationFrame(function () {
            firstMark.scrollIntoView({ block: 'center', behavior: 'smooth' });
          });
        }
      } else {
        els.pageModalHighlightBar.hidden = true;
        els.pageModalBody.scrollTop = 0;
      }
    } catch (_err) {
      els.pageModalContent.replaceChildren();
      const errDiv = document.createElement('div');
      errDiv.className = 'page-paper-error';
      errDiv.textContent = 'Błąd połączenia podczas ładowania treści strony.';
      els.pageModalContent.appendChild(errDiv);
    }
  }

  function openPageInspector(docId, pageNumber, filename, highlightQuery) {
    if (!docId) return;
    closeApiDrawer();
    closeMobileSidebar();
    closeAnalyticsModal();
    closeSummaryModal();

    const docObj = state.documents.find(function (d) {
      return d.id === docId;
    });

    state.inspector.isOpen = true;
    state.inspector.documentId = docId;
    state.inspector.filename = filename || (docObj && docObj.filename) || 'Dokument PDF';
    state.inspector.pageNumber = Math.max(1, parseInt(pageNumber, 10) || 1);
    state.inspector.totalPages = (docObj && docObj.page_count) || state.inspector.pageNumber;
    state.inspector.highlightTerms = extractHighlightTerms(highlightQuery || '');

    els.pageModal.hidden = false;
    loadInspectorPage(state.inspector.pageNumber);
    els.pageModalClose.focus();
  }

  function closePageInspector() {
    if (!state.inspector.isOpen) return;
    state.inspector.isOpen = false;
    els.pageModal.hidden = true;
  }

  /* ==========================================================================
     v1.2.0: Instant Full-Text Phrase Search in Sidebar (POST /api/search)
     ========================================================================== */

  /**
   * Highlights exact Polish-diacritic-insensitive substring occurrences inside a snippet
   * using strictly createTextNode and createElement('mark').
   */
  function appendHighlightedPhrase(container, snippetText, phrase) {
    const raw = String(snippetText || '');
    const foldedRaw = foldPolishForHighlight(raw);
    const foldedPhrase = foldPolishForHighlight(phrase).trim();

    if (!foldedPhrase || foldedPhrase.length < 2) {
      container.appendChild(document.createTextNode(raw));
      return;
    }

    let cursor = 0;
    let idx = foldedRaw.indexOf(foldedPhrase, cursor);
    while (idx !== -1) {
      if (idx > cursor) {
        container.appendChild(document.createTextNode(raw.slice(cursor, idx)));
      }
      const mark = document.createElement('mark');
      mark.className = 'inspector-mark';
      mark.textContent = raw.slice(idx, idx + foldedPhrase.length);
      container.appendChild(mark);
      cursor = idx + foldedPhrase.length;
      idx = foldedRaw.indexOf(foldedPhrase, cursor);
    }

    if (cursor < raw.length) {
      container.appendChild(document.createTextNode(raw.slice(cursor)));
    }
  }

  function clearDocumentSearch(resetInput) {
    if (state.searchDebounceId) {
      window.clearTimeout(state.searchDebounceId);
      state.searchDebounceId = null;
    }
    state.lastSearchQuery = '';
    if (resetInput && els.docSearchInput) {
      els.docSearchInput.value = '';
    }
    const hasInput = Boolean(els.docSearchInput && els.docSearchInput.value.length > 0);
    if (els.docSearchClear) {
      els.docSearchClear.hidden = !hasInput;
    }
    if (els.docSearchKbd) {
      els.docSearchKbd.hidden = hasInput;
    }
    if (els.docSearchMeta) {
      els.docSearchMeta.hidden = true;
      els.docSearchMeta.textContent = '';
    }
    if (els.docSearchResults) {
      els.docSearchResults.hidden = true;
      els.docSearchResults.replaceChildren();
    }
  }

  async function runDocumentSearch(rawQuery) {
    const query = String(rawQuery || '').trim();
    const hasInput = Boolean(els.docSearchInput && els.docSearchInput.value.length > 0);
    if (els.docSearchClear) {
      els.docSearchClear.hidden = !hasInput;
    }
    if (els.docSearchKbd) {
      els.docSearchKbd.hidden = hasInput;
    }
    if (query.length < 2) {
      clearDocumentSearch(false);
      return;
    }

    state.lastSearchQuery = query;

    if (state.documents.length === 0 || state.selectedDocIds.size === 0) {
      els.docSearchMeta.hidden = false;
      els.docSearchMeta.textContent = 'Zaznacz przynajmniej jeden dokument, aby wyszukać.';
      els.docSearchResults.hidden = true;
      els.docSearchResults.replaceChildren();
      return;
    }

    els.docSearchMeta.hidden = false;
    els.docSearchMeta.textContent = 'Szukanie…';

    try {
      const response = await apiFetch('/api/search', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          query: query,
          document_ids: getEffectiveDocumentIds(),
          limit: 20,
        }),
      });
      const data = await parseJsonSafe(response);

      // Ignore stale responses if user kept typing
      if (state.lastSearchQuery !== query) return;

      if (!response.ok || !data) {
        els.docSearchMeta.textContent = extractErrorDetail(data, 'Błąd wyszukiwania fraz.');
        els.docSearchResults.hidden = true;
        els.docSearchResults.replaceChildren();
        return;
      }

      const results = Array.isArray(data.results) ? data.results : [];
      const totalMatches = Number(data.total_matches) || 0;
      const latency =
        typeof data.latency_ms === 'number'
          ? data.latency_ms < 10
            ? data.latency_ms.toFixed(1).replace('.', ',')
            : String(Math.round(data.latency_ms))
          : '0';

      els.docSearchResults.replaceChildren();

      if (results.length === 0) {
        els.docSearchMeta.textContent =
          'Brak trafień dla „' + query + '” · ' + latency + ' ms';
        els.docSearchResults.hidden = true;
        return;
      }

      const pagesWord = results.length === 1 ? 'stronie' : 'stronach';
      els.docSearchMeta.textContent =
        'Znaleziono ' +
        totalMatches +
        ' trafień na ' +
        results.length +
        ' ' +
        pagesWord +
        ' · ' +
        latency +
        ' ms';

      results.forEach(function (hit) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'search-hit-card';
        btn.title = 'Otwórz stronę ' + hit.page_number + ' w podglądzie dokumentu';

        const top = document.createElement('div');
        top.className = 'search-hit-top';

        const fileSpan = document.createElement('span');
        fileSpan.className = 'search-hit-file';
        fileSpan.textContent = hit.filename || 'Dokument PDF';

        const badgeRow = document.createElement('span');
        badgeRow.className = 'search-hit-badges';

        const pageBadge = document.createElement('span');
        pageBadge.className = 'meta-badge meta-badge-pages mono-num';
        pageBadge.textContent = 'Strona ' + (hit.page_number || 1);

        const countBadge = document.createElement('span');
        countBadge.className = 'meta-badge mono-num';
        countBadge.textContent = (hit.match_count || 1) + ' traf.';

        badgeRow.appendChild(pageBadge);
        badgeRow.appendChild(countBadge);
        top.appendChild(fileSpan);
        top.appendChild(badgeRow);

        const snippetP = document.createElement('p');
        snippetP.className = 'search-hit-snippet';
        appendHighlightedPhrase(snippetP, hit.snippet || '', query);

        btn.appendChild(top);
        btn.appendChild(snippetP);

        btn.addEventListener('click', function () {
          closeMobileSidebar();
          openPageInspector(hit.document_id, hit.page_number || 1, hit.filename, query);
        });

        els.docSearchResults.appendChild(btn);
      });

      els.docSearchResults.hidden = false;
    } catch (_err) {
      if (state.lastSearchQuery !== query) return;
      els.docSearchMeta.textContent = 'Błąd połączenia podczas wyszukiwania.';
      els.docSearchResults.hidden = true;
    }
  }

  function scheduleDocumentSearch(rawValue) {
    const hasVal = Boolean(rawValue && rawValue.length > 0);
    if (els.docSearchClear) {
      els.docSearchClear.hidden = !hasVal;
    }
    if (els.docSearchKbd) {
      els.docSearchKbd.hidden = hasVal;
    }
    if (state.searchDebounceId) {
      window.clearTimeout(state.searchDebounceId);
      state.searchDebounceId = null;
    }
    const trimmed = String(rawValue || '').trim();
    if (trimmed.length < 2) {
      clearDocumentSearch(false);
      return;
    }
    state.searchDebounceId = window.setTimeout(function () {
      runDocumentSearch(trimmed);
    }, 240);
  }

  /* ==========================================================================
     v1.2.0: RAG Session Analytics Modal (GET /api/analytics)
     ========================================================================== */

  function formatUptime(totalSeconds) {
    const s = Math.max(0, Math.floor(Number(totalSeconds) || 0));
    if (s < 60) return s + ' s';
    const mins = Math.floor(s / 60);
    const remS = s % 60;
    if (mins < 60) return mins + ' min ' + remS + ' s';
    const hrs = Math.floor(mins / 60);
    const remM = mins % 60;
    return hrs + ' godz. ' + remM + ' min';
  }

  function renderAnalyticsData(data) {
    if (!data || typeof data !== 'object') return;
    const total = Number(data.total_queries) || 0;
    const grounded = Number(data.grounded_queries) || 0;
    const ungrounded = Number(data.ungrounded_queries) || 0;
    const groundingPct = Number(data.grounding_rate_pct) || 0;
    const rateLimited = Number(data.rate_limited_requests) || 0;
    const searchQueries = Number(data.search_queries) || 0;
    const avgLatency = Number(data.avg_latency_ms) || 0;
    const uptime = Number(data.uptime_seconds) || 0;

    els.analyticsSubtitle.textContent =
      'Czas pracy sesji: ' + formatUptime(uptime) + ' · Wyszukiwania fraz: ' + searchQueries;

    els.kpiTotalQueries.textContent = String(total);
    els.kpiGroundedSub.textContent =
      grounded + ' potwierdzonych · ' + ungrounded + ' bez źródeł';
    els.kpiGroundingRate.textContent =
      (Number.isInteger(groundingPct)
        ? String(groundingPct)
        : groundingPct.toFixed(1).replace('.', ',')) + '%';
    els.kpiAvgLatency.textContent =
      (avgLatency < 10 && avgLatency > 0
        ? avgLatency.toFixed(1).replace('.', ',')
        : String(Math.round(avgLatency))) + ' ms';
    els.kpiSearchQueries.textContent = 'Wyszukiwania fraz: ' + searchQueries;
    els.kpiRateLimited.textContent = String(rateLimited);

    const topDocs = Array.isArray(data.top_cited_documents) ? data.top_cited_documents : [];
    els.analyticsTopDocs.replaceChildren();

    if (topDocs.length === 0) {
      els.analyticsDocsEmpty.hidden = false;
      return;
    }

    els.analyticsDocsEmpty.hidden = true;
    const maxCount = Math.max(
      1,
      topDocs.reduce(function (acc, item) {
        return Math.max(acc, Number(item.citations_count) || 0);
      }, 0)
    );

    topDocs.forEach(function (item) {
      const count = Number(item.citations_count) || 0;
      const pct = Math.max(4, Math.round((count / maxCount) * 100));

      const row = document.createElement('div');
      row.className = 'bar-row';

      const head = document.createElement('div');
      head.className = 'bar-row-head';

      const nameEl = document.createElement('span');
      nameEl.className = 'bar-row-name';
      nameEl.textContent = item.filename || 'Dokument PDF';

      const countEl = document.createElement('span');
      countEl.className = 'bar-row-count mono-num';
      const labelWord = count === 1 ? 'cytowanie' : count < 5 ? 'cytowania' : 'cytowań';
      countEl.textContent = count + ' ' + labelWord;

      head.appendChild(nameEl);
      head.appendChild(countEl);

      const track = document.createElement('div');
      track.className = 'bar-track';
      const fill = document.createElement('div');
      fill.className = 'bar-fill';
      fill.style.width = pct + '%';
      track.appendChild(fill);

      row.appendChild(head);
      row.appendChild(track);
      els.analyticsTopDocs.appendChild(row);
    });
  }

  async function loadAnalytics() {
    if (els.analyticsRefreshBtn) els.analyticsRefreshBtn.disabled = true;
    try {
      const response = await apiFetch('/api/analytics', {
        headers: { Accept: 'application/json' },
      });
      const data = await parseJsonSafe(response);
      if (!response.ok || !data) {
        showToast(extractErrorDetail(data, 'Nie udało się pobrać statystyk sesji.'), 'error');
        return;
      }
      renderAnalyticsData(data);
    } catch (_err) {
      showToast('Błąd połączenia podczas pobierania statystyk.', 'error');
    } finally {
      if (els.analyticsRefreshBtn) els.analyticsRefreshBtn.disabled = false;
    }
  }

  function openAnalyticsModal() {
    closeApiDrawer();
    closeMobileSidebar();
    closePageInspector();
    closeSummaryModal();
    state.analyticsOpen = true;
    els.analyticsModal.hidden = false;
    if (els.analyticsBtn) {
      els.analyticsBtn.setAttribute('aria-expanded', 'true');
    }
    loadAnalytics();
    els.analyticsModalClose.focus();
  }

  function closeAnalyticsModal() {
    if (!state.analyticsOpen) return;
    state.analyticsOpen = false;
    els.analyticsModal.hidden = true;
    if (els.analyticsBtn) {
      els.analyticsBtn.setAttribute('aria-expanded', 'false');
    }
  }

  /* ==========================================================================
     v1.3.0: Document Summary & Key Fact Extraction Modal ("Analiza dokumentu")
     ========================================================================== */

  const FACT_CATEGORY_LABELS = {
    kwota: 'Kwota',
    procent: 'Procent',
    termin: 'Termin / SLA',
    kontakt: 'Kontakt',
    standard: 'Standard',
  };

  function renderSummaryData(data, doc) {
    els.summaryModalContent.replaceChildren();
    if (!data || typeof data !== 'object') return;

    const pages = Number(data.page_count) || (doc && doc.page_count) || 0;
    const words = Number(data.word_count) || 0;
    const readMin = Math.max(1, Number(data.estimated_read_minutes) || 1);

    els.summaryModalTitle.textContent = data.filename || (doc && doc.filename) || 'Analiza dokumentu';
    els.summaryModalStats.textContent =
      pages + ' str. · ~' + words + ' słów · ~' + readMin + ' min czytania';

    // 1. Extracted facts section
    const factsSection = document.createElement('section');
    factsSection.className = 'summary-section';
    const factsTitle = document.createElement('h3');
    factsTitle.className = 'drawer-section-title';
    factsTitle.textContent = 'Kluczowe dane i parametry';
    factsSection.appendChild(factsTitle);

    const facts = Array.isArray(data.extracted_facts) ? data.extracted_facts : [];
    if (facts.length > 0) {
      const grid = document.createElement('div');
      grid.className = 'facts-grid';
      facts.forEach(function (fact) {
        const cat = String(fact.category || 'standard').toLowerCase();
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'fact-chip fact-' + cat;
        chip.title = 'Kliknij, aby otworzyć stronę ' + (fact.page_number || 1) + ' z podświetleniem';

        const catSpan = document.createElement('span');
        catSpan.className = 'fact-cat';
        catSpan.textContent = FACT_CATEGORY_LABELS[cat] || cat;

        const valSpan = document.createElement('span');
        valSpan.className = 'fact-val mono-num';
        valSpan.textContent = String(fact.value || '');

        const pageSpan = document.createElement('span');
        pageSpan.className = 'fact-page mono-num';
        pageSpan.textContent = 'str. ' + (fact.page_number || 1);

        chip.appendChild(catSpan);
        chip.appendChild(valSpan);
        chip.appendChild(pageSpan);

        chip.addEventListener('click', function () {
          closeSummaryModal();
          openPageInspector(
            data.document_id || (doc && doc.id),
            fact.page_number || 1,
            data.filename || (doc && doc.filename),
            String(fact.value || '')
          );
        });
        grid.appendChild(chip);
      });
      factsSection.appendChild(grid);
    } else {
      const emptyFacts = document.createElement('p');
      emptyFacts.className = 'analytics-empty-note';
      emptyFacts.textContent = 'Nie wykryto ustrukturyzowanych kwot, terminów ani standardów.';
      factsSection.appendChild(emptyFacts);
    }
    els.summaryModalContent.appendChild(factsSection);

    // 2. Per-page highlights section
    const hlSection = document.createElement('section');
    hlSection.className = 'summary-section';
    const hlTitle = document.createElement('h3');
    hlTitle.className = 'drawer-section-title';
    hlTitle.textContent = 'Najważniejsze punkty wg stron';
    hlSection.appendChild(hlTitle);

    const highlights = Array.isArray(data.key_highlights) ? data.key_highlights : [];
    if (highlights.length > 0) {
      const list = document.createElement('ul');
      list.className = 'highlights-list';
      highlights.forEach(function (hl) {
        const li = document.createElement('li');
        li.className = 'highlight-row';

        const pBtn = document.createElement('button');
        pBtn.type = 'button';
        pBtn.className = 'highlight-page-btn mono-num';
        pBtn.appendChild(createIcon('icon-bookmark', 'icon-xs'));
        const pSpan = document.createElement('span');
        pSpan.textContent = 'Strona ' + (hl.page_number || 1);
        pBtn.appendChild(pSpan);
        pBtn.title = 'Otwórz stronę ' + (hl.page_number || 1) + ' w podglądzie';
        pBtn.addEventListener('click', function () {
          closeSummaryModal();
          openPageInspector(
            data.document_id || (doc && doc.id),
            hl.page_number || 1,
            data.filename || (doc && doc.filename),
            String(hl.text || '').slice(0, 120)
          );
        });

        const textP = document.createElement('p');
        textP.className = 'highlight-text';
        textP.textContent = String(hl.text || '');

        li.appendChild(pBtn);
        li.appendChild(textP);
        list.appendChild(li);
      });
      hlSection.appendChild(list);
    } else {
      const emptyHl = document.createElement('p');
      emptyHl.className = 'analytics-empty-note';
      emptyHl.textContent = 'Brak wyodrębnionych punktów kluczowych.';
      hlSection.appendChild(emptyHl);
    }
    els.summaryModalContent.appendChild(hlSection);

    // 3. Suggested starter questions for this document
    const questions = Array.isArray(data.suggested_questions)
      ? data.suggested_questions.filter(function (q) {
          return typeof q === 'string' && q.trim().length > 0;
        })
      : [];
    if (questions.length > 0) {
      const qSection = document.createElement('section');
      qSection.className = 'summary-section';
      const qTitle = document.createElement('h3');
      qTitle.className = 'drawer-section-title';
      qTitle.textContent = 'Proponowane pytania do tego dokumentu';
      qSection.appendChild(qTitle);

      const qList = document.createElement('div');
      qList.className = 'followups-list';
      questions.forEach(function (qText) {
        const pill = document.createElement('button');
        pill.type = 'button';
        pill.className = 'followup-pill';
        pill.appendChild(createIcon('icon-corner-down-right', 'icon-xs'));
        const span = document.createElement('span');
        span.textContent = qText;
        pill.appendChild(span);
        pill.addEventListener('click', function () {
          const targetId = data.document_id || (doc && doc.id);
          closeSummaryModal();
          if (targetId) {
            state.selectedDocIds = new Set([targetId]);
            renderDocuments();
          }
          setQueryMode('ask');
          submitQuestion(qText);
        });
        qList.appendChild(pill);
      });
      qSection.appendChild(qList);
      els.summaryModalContent.appendChild(qSection);
    }
  }

  async function openSummaryModal(doc) {
    if (!doc || !doc.id) return;
    closeApiDrawer();
    closeMobileSidebar();
    closePageInspector();
    closeAnalyticsModal();

    state.summaryOpen = true;
    els.summaryModal.hidden = false;
    els.summaryModalTitle.textContent = doc.filename || 'Analiza dokumentu';
    els.summaryModalStats.textContent = 'Analizowanie zawartości i ekstrakcja kluczowych danych…';

    els.summaryModalContent.replaceChildren();
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'page-paper-loading';
    const spinner = document.createElement('span');
    spinner.className = 'spinner';
    spinner.setAttribute('aria-hidden', 'true');
    const loadingLabel = document.createElement('span');
    loadingLabel.textContent = 'Przygotowywanie streszczenia dokumentu…';
    loadingDiv.appendChild(spinner);
    loadingDiv.appendChild(loadingLabel);
    els.summaryModalContent.appendChild(loadingDiv);

    els.summaryModalClose.focus();

    try {
      const response = await apiFetch(
        '/api/documents/' + encodeURIComponent(doc.id) + '/summary',
        { headers: { Accept: 'application/json' } }
      );
      const data = await parseJsonSafe(response);
      if (!state.summaryOpen) return;

      if (!response.ok || !data) {
        els.summaryModalStats.textContent = 'Nie udało się przeanalizować dokumentu';
        els.summaryModalContent.replaceChildren();
        const errDiv = document.createElement('div');
        errDiv.className = 'page-paper-error';
        errDiv.textContent = extractErrorDetail(
          data,
          'Nie udało się wygenerować podsumowania dokumentu.'
        );
        els.summaryModalContent.appendChild(errDiv);
        return;
      }

      renderSummaryData(data, doc);
    } catch (_err) {
      if (!state.summaryOpen) return;
      els.summaryModalStats.textContent = 'Błąd połączenia';
      els.summaryModalContent.replaceChildren();
      const errDiv = document.createElement('div');
      errDiv.className = 'page-paper-error';
      errDiv.textContent = 'Błąd sieci podczas pobierania streszczenia dokumentu.';
      els.summaryModalContent.appendChild(errDiv);
    }
  }

  function closeSummaryModal() {
    if (!state.summaryOpen) return;
    state.summaryOpen = false;
    els.summaryModal.hidden = true;
  }

  /* ==========================================================================
     Drawers, Mobile Sidebar & Event Wiring
     ========================================================================== */

  function openApiDrawer() {
    closeMobileSidebar();
    els.apiDrawer.hidden = false;
    els.overlayBackdrop.hidden = false;
    els.apiSettingsToggle.setAttribute('aria-expanded', 'true');
    fetchStatus();
  }

  function closeApiDrawer() {
    els.apiDrawer.hidden = true;
    els.apiSettingsToggle.setAttribute('aria-expanded', 'false');
    if (!els.sidebar.classList.contains('is-open')) {
      els.overlayBackdrop.hidden = true;
    }
  }

  function openMobileSidebar() {
    closeApiDrawer();
    els.sidebar.classList.add('is-open');
    els.overlayBackdrop.hidden = false;
    els.mobileSidebarToggle.setAttribute('aria-expanded', 'true');
  }

  function closeMobileSidebar() {
    els.sidebar.classList.remove('is-open');
    els.mobileSidebarToggle.setAttribute('aria-expanded', 'false');
    if (els.apiDrawer.hidden) {
      els.overlayBackdrop.hidden = true;
    }
  }

  function togglePasswordVisibility(inputEl) {
    inputEl.type = inputEl.type === 'password' ? 'text' : 'password';
  }

  function bindEvents() {
    // Header & drawers
    if (els.analyticsBtn) {
      els.analyticsBtn.addEventListener('click', openAnalyticsModal);
    }
    if (els.analyticsRefreshBtn) {
      els.analyticsRefreshBtn.addEventListener('click', loadAnalytics);
    }
    if (els.analyticsModalClose) {
      els.analyticsModalClose.addEventListener('click', closeAnalyticsModal);
    }
    if (els.analyticsModal) {
      els.analyticsModal.addEventListener('click', function (event) {
        if (event.target === els.analyticsModal) {
          closeAnalyticsModal();
        }
      });
    }
    if (els.themeToggleBtn) {
      els.themeToggleBtn.addEventListener('click', toggleTheme);
    }
    if (els.exportMdBtn) {
      els.exportMdBtn.addEventListener('click', exportConversationMarkdown);
    }

    // Sidebar phrase search
    if (els.docSearchInput) {
      els.docSearchInput.addEventListener('input', function () {
        scheduleDocumentSearch(els.docSearchInput.value);
      });
      els.docSearchInput.addEventListener('keydown', function (event) {
        if (event.key === 'Enter') {
          event.preventDefault();
          if (state.searchDebounceId) {
            window.clearTimeout(state.searchDebounceId);
            state.searchDebounceId = null;
          }
          runDocumentSearch(els.docSearchInput.value);
        } else if (event.key === 'Escape' && els.docSearchInput.value) {
          event.stopPropagation();
          clearDocumentSearch(true);
        }
      });
    }
    if (els.docSearchClear) {
      els.docSearchClear.addEventListener('click', function () {
        clearDocumentSearch(true);
        if (els.docSearchInput) els.docSearchInput.focus();
      });
    }

    // Summary modal controls
    if (els.summaryModalClose) {
      els.summaryModalClose.addEventListener('click', closeSummaryModal);
    }
    if (els.summaryModal) {
      els.summaryModal.addEventListener('click', function (event) {
        if (event.target === els.summaryModal) {
          closeSummaryModal();
        }
      });
    }

    // Composer mode toggle (Zapytaj AI vs Porównaj dokumenty)
    if (els.modeAskBtn) {
      els.modeAskBtn.addEventListener('click', function () {
        setQueryMode('ask');
      });
    }
    if (els.modeCompareBtn) {
      els.modeCompareBtn.addEventListener('click', function () {
        setQueryMode('compare');
      });
    }

    // Page Inspector modal controls
    els.pageModalClose.addEventListener('click', closePageInspector);
    els.pageModal.addEventListener('click', function (event) {
      if (event.target === els.pageModal) {
        closePageInspector();
      }
    });
    els.pageModalPrev.addEventListener('click', function () {
      if (state.inspector.pageNumber > 1) {
        loadInspectorPage(state.inspector.pageNumber - 1);
      }
    });
    els.pageModalNext.addEventListener('click', function () {
      if (state.inspector.pageNumber < state.inspector.totalPages) {
        loadInspectorPage(state.inspector.pageNumber + 1);
      }
    });

    els.apiSettingsToggle.addEventListener('click', function () {
      if (els.apiDrawer.hidden) {
        openApiDrawer();
      } else {
        closeApiDrawer();
      }
    });
    els.apiDrawerClose.addEventListener('click', closeApiDrawer);
    els.saveDrawerBtn.addEventListener('click', closeApiDrawer);

    els.mobileSidebarToggle.addEventListener('click', openMobileSidebar);
    els.mobileSidebarClose.addEventListener('click', closeMobileSidebar);

    els.overlayBackdrop.addEventListener('click', function () {
      closeApiDrawer();
      closeMobileSidebar();
    });

    document.addEventListener('keydown', function (event) {
      if ((event.ctrlKey || event.metaKey) && String(event.key || '').toLowerCase() === 'k') {
        event.preventDefault();
        closeSummaryModal();
        closeAnalyticsModal();
        closePageInspector();
        closeApiDrawer();
        if (window.innerWidth <= 960 && !els.sidebar.classList.contains('is-open')) {
          openMobileSidebar();
        }
        if (els.docSearchInput) {
          els.docSearchInput.focus();
          els.docSearchInput.select();
        }
        return;
      }

      if (event.key === 'Escape') {
        if (state.summaryOpen) {
          closeSummaryModal();
          return;
        }
        if (state.analyticsOpen) {
          closeAnalyticsModal();
          return;
        }
        if (state.inspector.isOpen) {
          closePageInspector();
          return;
        }
        closeApiDrawer();
        closeMobileSidebar();
      } else if (state.inspector.isOpen) {
        if (event.key === 'ArrowLeft' && state.inspector.pageNumber > 1) {
          loadInspectorPage(state.inspector.pageNumber - 1);
        } else if (
          event.key === 'ArrowRight' &&
          state.inspector.pageNumber < state.inspector.totalPages
        ) {
          loadInspectorPage(state.inspector.pageNumber + 1);
        }
      }
    });

    // Dropzone click, keyboard & drag-and-drop
    els.dropzone.addEventListener('click', function () {
      els.fileInput.click();
    });

    els.dropzone.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        els.fileInput.click();
      }
    });

    els.fileInput.addEventListener('change', function () {
      if (els.fileInput.files && els.fileInput.files[0]) {
        handleFileUpload(els.fileInput.files[0]);
      }
    });

    ['dragenter', 'dragover'].forEach(function (evtName) {
      els.dropzone.addEventListener(evtName, function (event) {
        event.preventDefault();
        event.stopPropagation();
        els.dropzone.classList.add('is-dragover');
      });
    });

    ['dragleave', 'drop'].forEach(function (evtName) {
      els.dropzone.addEventListener(evtName, function (event) {
        event.preventDefault();
        event.stopPropagation();
        els.dropzone.classList.remove('is-dragover');
      });
    });

    els.dropzone.addEventListener('drop', function (event) {
      const files = event.dataTransfer && event.dataTransfer.files;
      if (files && files[0]) {
        handleFileUpload(files[0]);
      }
    });

    // Load samples & toggle all docs
    els.loadSamplesBtn.addEventListener('click', handleLoadSamples);

    els.toggleAllDocsBtn.addEventListener('click', function () {
      const allSelected = state.selectedDocIds.size === state.documents.length;
      if (allSelected) {
        state.selectedDocIds.clear();
      } else {
        state.selectedDocIds = new Set(
          state.documents.map(function (d) {
            return d.id;
          })
        );
      }
      renderDocuments();
      if (state.lastSearchQuery.length >= 2) {
        runDocumentSearch(state.lastSearchQuery);
      }
    });

    // Synchronized Settings (Sidebar <-> Drawer)
    function onTopKChange(val) {
      const parsed = Math.max(1, Math.min(8, parseInt(val, 10) || 4));
      state.topK = parsed;
      syncSettingsUI();
    }

    function onProviderChange(val) {
      state.providerOverride = val || 'default';
      syncSettingsUI();
    }

    function onApiKeyChange(val) {
      state.apiKey = val || '';
      syncSettingsUI();
    }

    els.sidebarTopkRange.addEventListener('input', function () {
      onTopKChange(els.sidebarTopkRange.value);
    });
    els.drawerTopkRange.addEventListener('input', function () {
      onTopKChange(els.drawerTopkRange.value);
    });

    els.sidebarProviderSelect.addEventListener('change', function () {
      onProviderChange(els.sidebarProviderSelect.value);
    });
    els.drawerProviderSelect.addEventListener('change', function () {
      onProviderChange(els.drawerProviderSelect.value);
    });

    els.sidebarApikeyInput.addEventListener('input', function () {
      onApiKeyChange(els.sidebarApikeyInput.value);
    });
    els.drawerApikeyInput.addEventListener('input', function () {
      onApiKeyChange(els.drawerApikeyInput.value);
    });

    els.sidebarApikeyToggle.addEventListener('click', function () {
      togglePasswordVisibility(els.sidebarApikeyInput);
    });
    els.drawerApikeyToggle.addEventListener('click', function () {
      togglePasswordVisibility(els.drawerApikeyInput);
    });

    els.resetSettingsBtn.addEventListener('click', function () {
      state.topK = 4;
      state.providerOverride = 'default';
      state.apiKey = '';
      syncSettingsUI();
      showToast('Przywrócono domyślne ustawienia sesji.', 'success');
    });

    // Sample question cards
    els.samplePromptsGrid.addEventListener('click', function (event) {
      const card = event.target.closest('.prompt-card');
      if (!card || card.disabled) return;
      const question = card.getAttribute('data-question');
      if (question) {
        submitQuestion(question);
      }
    });

    // Reset conversation
    els.resetChatBtn.addEventListener('click', function () {
      state.messageCount = 0;
      state.conversation = [];
      els.messagesFeed.replaceChildren();
      updateConversationVisibility();
      updateExportButton();
      els.questionInput.focus();
    });

    // Composer form & keyboard
    els.questionInput.addEventListener('input', autoResizeTextarea);

    els.questionInput.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        if (!els.sendBtn.disabled) {
          submitQuestion(els.questionInput.value);
        }
      }
    });

    els.askForm.addEventListener('submit', function (event) {
      event.preventDefault();
      submitQuestion(els.questionInput.value);
    });
  }

  /* ==========================================================================
     Bootstrap
     ========================================================================== */

  async function init() {
    initTheme();
    bindEvents();
    syncSettingsUI();
    autoResizeTextarea();
    updateConversationVisibility();
    updateExportButton();
    await detectBackendAndLoadStatus();
    await fetchDocuments(true);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
