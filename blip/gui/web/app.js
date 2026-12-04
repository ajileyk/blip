(() => {
  "use strict";

  const RING_CIRCUMFERENCE = 389.56;
  const TYPICAL_SCORE = 80;
  const AXES = [
    { key: "speed", label: "Speed" },
    { key: "stability", label: "Stability" },
    { key: "packet_loss", label: "Packet loss" },
    { key: "device_health", label: "Device health" },
    { key: "security", label: "Security" },
  ];
  const AXIS_FALLBACK_TOOLTIPS = {
    speed: "How fast devices respond on average (Avg Latency).",
    stability: "How steady response times stay without sudden lag spikes.",
    packet_loss: "How much data arrives without dropping.",
    device_health: "Share of devices responding normally instead of slowing down or offline.",
    security: "Checks for unfamiliar new devices and risky open ports.",
  };
  const READINESS = [
    { key: "video_calls", label: "Video calls", latencyLimit: 100, lossLimit: 1 },
    { key: "online_gaming", label: "Online gaming", latencyLimit: 50, lossLimit: 1 },
    { key: "hd_streaming", label: "HD streaming", latencyLimit: 150, lossLimit: 2 },
    { key: "web_browsing", label: "Web browsing", latencyLimit: 250, lossLimit: 5 },
  ];
  const ICONS = {
    router: '<path d="m5 10-2-5m16 5 2-5"></path><rect x="3" y="10" width="18" height="10" rx="2"></rect><path d="M7 15h.01M11 15h.01M15 15h.01"></path>',
    laptop: '<rect x="5" y="4" width="14" height="12" rx="1.5"></rect><path d="M3 20h18l-2-4H5z"></path>',
    phone: '<rect x="7" y="2.5" width="10" height="19" rx="2"></rect><path d="M11 18.5h2"></path>',
    tv: '<rect x="3" y="5" width="18" height="13" rx="2"></rect><path d="m8 22 4-4 4 4"></path>',
    iot: '<rect x="5" y="5" width="14" height="14" rx="3"></rect><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"></path><circle cx="12" cy="12" r="2"></circle>',
    devices: '<rect x="3" y="4" width="13" height="12" rx="2"></rect><path d="M7 20h5m-2.5-4v4"></path><rect x="17" y="8" width="4" height="12" rx="1.5"></rect>',
    "check-circle": '<circle cx="12" cy="12" r="9"></circle><path d="m8 12 2.5 2.5L16 9"></path>',
    "info-circle": '<circle cx="12" cy="12" r="9"></circle><path d="M12 11v5m0-8h.01"></path>',
    "alert-triangle": '<path d="M10.3 4.2 2.8 17.1A2 2 0 0 0 4.5 20h15a2 2 0 0 0 1.7-2.9L13.7 4.2a2 2 0 0 0-3.4 0Z"></path><path d="M12 9v4m0 3h.01"></path>',
    "x-circle": '<circle cx="12" cy="12" r="9"></circle><path d="m9 9 6 6m0-6-6 6"></path>',
    "chevron-right": '<path d="m9 18 6-6-6-6"></path>',
    sun: '<circle cx="12" cy="12" r="4"></circle><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"></path>',
    moon: '<path d="M20.5 15.5A8.5 8.5 0 0 1 8.5 3.5 8.5 8.5 0 1 0 20.5 15.5Z"></path>',
    shield: '<path d="M12 3 20 6v5c0 5-3.4 8.3-8 10-4.6-1.7-8-5-8-10V6z"></path><path d="m9 12 2 2 4-4"></path>',
    download: '<path d="M12 3v12m-5-5 5 5 5-5M4 20h16"></path>',
    copy: '<rect x="8" y="8" width="12" height="13" rx="2"></rect><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h2"></path>',
    "help-circle": '<circle cx="12" cy="12" r="9"></circle><path d="M9.6 9a2.5 2.5 0 1 1 4.4 1.6c-1.1 1.1-2 1.4-2 3"></path><path d="M12 17h.01"></path>',
    clock: '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3 2"></path>',
    ping: '<path d="M3 12h4l3-7 4 14 3-7h4"></path>',
    scan: '<path d="M4 8V5a1 1 0 0 1 1-1h3m8 0h3a1 1 0 0 1 1 1v3m0 8v3a1 1 0 0 1-1 1h-3m-8 0H5a1 1 0 0 1-1-1v-3"></path><circle cx="12" cy="12" r="3"></circle>',
  };

  const PAGE_TITLES = {
    dashboard: "Dashboard",
    devices: "Devices",
    "ping-test": "Live Watch",
    reports: "Reports",
    security: "Security",
  };

  let api = null;
  let initialized = false;
  let latestScan = null;
  let devices = [];
  let scanHistory = [];
  let actionPlan = {};
  let trendPoints = [];
  let nicknames = {};
  let sharedCopy = {};
  let glossaryItems = [];
  let insights = [];
  let radarDetails = {};
  let latestRadarAxes = {};
  let latestSummary = {};
  let latestWanStatus = {};
  let backendSecurityFindings = [];
  let ouiBuilt = null;
  let ouiCount = 0;
  let networkInfo = {};
  let trendMode = "typical";
  let sortKey = "ip_address";
  let sortDirection = "asc";
  let deviceFilter = "all";
  let inspectedDeviceKey = "";
  let inspectorReturnFocusTarget = null;
  let inspectorPendingPortIp = "";
  const deviceHistoryCache = new Map();
  let liveWatchRunning = false;
  let liveWatchInterval = 1;
  let liveHistory = [];
  let liveAlertDismissed = false;
  let pingOnceResults = [];
  let liveChartObserver = null;
  let lastLiveChartWidth = 0;
  let lastLiveChartHeight = 0;
  let trendChartObserver = null;
  let lastTrendWidth = 0;
  let lastTrendHeight = 0;
  let hudToastTimer = null;
  const trustedDevices = new Set();
  const expandedFindings = new Set();
  const expectedFindings = new Set();
  let selectedReportScanId = null;
  let selectedReportData = null;
  let isScanning = false;
  let latestScanComparison = null;
  let reportRequestSeq = 0;
  let securitySeverityFilter = "all";
  let selectedSecurityFindingKey = "";
  const securityGroupCollapsed = {
    high: false,
    medium: false,
    info: false,
    expected: true,
    recommendations: true,
  };
  let pendingNicknameDevice = null;
  let lastFocusedNicknameTrigger = null;
  let lastFocusedHelpTrigger = null;
  let lastFocusedAlertTrigger = null;
  let activeAlertResolver = null;
  let pendingPortScan = null;
  let copyFeedbackTimer = null;
  let tooltipTimer = null;
  let tooltipElement = null;
  let tooltipTarget = null;
  const securityResults = new Map();
  const PLACEHOLDER_DEVICE_NAMES = new Set([
    "",
    "-",
    "—",
    "n/a",
    "unknown",
    "unknown host",
    "unknown vendor",
    "unknown oui",
    "unknown device",
  ]);

  function icon(name, className = "icon") {
    return `<svg class="${className}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.devices}</svg>`;
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function number(value) {
    if (value === null || value === undefined || value === "") return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  function clamp(value, minimum, maximum) {
    return Math.min(maximum, Math.max(minimum, value));
  }

  function formatNumber(value, digits = 1) {
    const parsed = number(value);
    return parsed === null ? "—" : Number.isInteger(parsed) ? String(parsed) : parsed.toFixed(digits);
  }

  function formatMs(value) {
    const parsed = number(value);
    return parsed === null ? "—" : `${Math.round(parsed)} ms`;
  }

  function formatDate(value) {
    if (!value) return "Not yet scanned";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return String(value);
    return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(parsed);
  }

  function formatCompactDate(value) {
    if (!value) return "Not yet scanned";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return String(value);
    return new Intl.DateTimeFormat(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(parsed);
  }

  function setText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value === null || value === undefined ? "—" : String(value);
  }

  function pluralize(count, singular, plural = `${singular}s`) {
    return count === 1 ? singular : plural;
  }

  function ensureTooltipElement() {
    if (!tooltipElement) {
      tooltipElement = document.createElement("div");
      tooltipElement.id = "blip-tooltip";
      tooltipElement.className = "blip-tooltip";
      tooltipElement.setAttribute("role", "tooltip");
      tooltipElement.hidden = true;
      document.body.append(tooltipElement);
    }
    return tooltipElement;
  }

  function tooltipText(target) {
    if (!target) return "";
    const direct = (target.dataset && target.dataset.tooltip)
      || (typeof target.getAttribute === "function" && target.getAttribute("data-tooltip"));
    if (direct) return direct;
    const collapsed = (target.dataset && target.dataset.tooltipCollapsed)
      || (typeof target.getAttribute === "function" && target.getAttribute("data-tooltip-collapsed"));
    if (collapsed && window.innerWidth <= 900) {
      return collapsed;
    }
    return "";
  }

  function positionTooltip(target, tip) {
    const margin = 8;
    const rect = target.getBoundingClientRect();
    const tipRect = tip.getBoundingClientRect();
    if (window.innerWidth <= 900 && target.closest && target.closest(".sidebar")) {
      const left = clamp(rect.right + margin, margin, Math.max(margin, window.innerWidth - tipRect.width - margin));
      const top = clamp(rect.top + (rect.height - tipRect.height) / 2, margin, Math.max(margin, window.innerHeight - tipRect.height - margin));
      tip.style.left = `${Math.round(left)}px`;
      tip.style.top = `${Math.round(top)}px`;
      return;
    }
    let left = rect.left + (rect.width - tipRect.width) / 2;
    left = clamp(left, margin, Math.max(margin, window.innerWidth - tipRect.width - margin));
    let top = rect.top - tipRect.height - margin;
    if (top < margin) top = rect.bottom + margin;
    top = clamp(top, margin, Math.max(margin, window.innerHeight - tipRect.height - margin));
    tip.style.left = `${Math.round(left)}px`;
    tip.style.top = `${Math.round(top)}px`;
  }

  function hideTooltip() {
    if (tooltipTimer) {
      clearTimeout(tooltipTimer);
      tooltipTimer = null;
    }
    if (tooltipTarget && tooltipTarget.getAttribute("aria-describedby") === "blip-tooltip") {
      tooltipTarget.removeAttribute("aria-describedby");
    }
    tooltipTarget = null;
    if (tooltipElement) {
      tooltipElement.classList.remove("is-visible");
      tooltipElement.hidden = true;
    }
  }

  function showTooltip(target) {
    if (!target || !target.isConnected) return;
    const text = tooltipText(target);
    if (!text) return;
    if (tooltipTarget && tooltipTarget !== target && tooltipTarget.getAttribute("aria-describedby") === "blip-tooltip") {
      tooltipTarget.removeAttribute("aria-describedby");
    }
    const tip = ensureTooltipElement();
    tooltipTarget = target;
    tip.textContent = text;
    tip.hidden = false;
    positionTooltip(target, tip);
    tip.classList.add("is-visible");
    target.setAttribute("aria-describedby", "blip-tooltip");
  }

  function scheduleTooltip(target, delayMs) {
    if (tooltipTimer) {
      clearTimeout(tooltipTimer);
      tooltipTimer = null;
    }
    if (!tooltipText(target)) return;
    if (delayMs <= 0) {
      showTooltip(target);
    } else {
      tooltipTimer = setTimeout(() => {
        tooltipTimer = null;
        showTooltip(target);
      }, delayMs);
    }
  }

  function initTooltips() {
    document.addEventListener("pointerover", (event) => {
      const trigger = event.target.closest && event.target.closest("[data-tooltip], [data-tooltip-collapsed]");
      if (!trigger || !tooltipText(trigger)) {
        if (tooltipTarget) hideTooltip();
        return;
      }
      if (trigger !== tooltipTarget) scheduleTooltip(trigger, 200);
    });
    document.addEventListener("pointerout", (event) => {
      if (!tooltipTarget) return;
      const next = event.relatedTarget && event.relatedTarget.closest && event.relatedTarget.closest("[data-tooltip], [data-tooltip-collapsed]");
      if (next !== tooltipTarget) hideTooltip();
    });
    document.addEventListener("focusin", (event) => {
      const trigger = event.target.closest && event.target.closest("[data-tooltip], [data-tooltip-collapsed]");
      if (!trigger || !tooltipText(trigger)) return;
      let keyboardFocus = true;
      try {
        keyboardFocus = trigger.matches(":focus-visible");
      } catch (_error) {
        keyboardFocus = true;
      }
      if (keyboardFocus) scheduleTooltip(trigger, 0);
    });
    document.addEventListener("focusout", () => hideTooltip());
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") hideTooltip();
    });
    document.addEventListener("scroll", hideTooltip, true);
    window.addEventListener("resize", () => {
      hideTooltip();
      refreshDeviceTruncationTooltips();
    });
    document.addEventListener("click", (event) => {
      if (event.target.closest && event.target.closest("[data-help-open]")) {
        hideTooltip();
      }
      if (event.target.closest && event.target.closest("[data-page-target]")) {
        hideTooltip();
        if (event.target.closest('[data-page-target="devices"]')) {
          requestAnimationFrame(refreshDeviceTruncationTooltips);
        }
      }
    });
  }

  function setPill(element, label, tone) {
    if (!element) return;
    element.className = `status-pill status-${tone || "neutral"}`;
    const dot = document.createElement("span");
    dot.className = "status-dot-glyph";
    dot.setAttribute("aria-hidden", "true");
    const text = document.createElement("span");
    text.textContent = label;
    element.replaceChildren(dot, text);
  }

  function statusStyle(status) {
    const value = String(status || "").toLowerCase();
    if (["healthy", "ready", "connected", "saved", "copied", "all clear", "excellent", "good"].includes(value)) {
      return { tone: "ok" };
    }
    if (["slow", "limited", "warning", "checking", "fair", "review findings"].includes(value)) {
      return { tone: "warn" };
    }
    if (["unreachable", "not ready", "failed", "error", "needs attention", "poor"].includes(value)) {
      return { tone: "bad" };
    }
    if (["info", "informational"].includes(value)) return { tone: "info" };
    return { tone: "neutral" };
  }

  function getBridge() {
    const bridge = window.pywebview && window.pywebview.api;
    if (!bridge) throw new Error("The local Python bridge is not available.");
    return bridge;
  }

  function setConnectionStatus(label, tone) {
    const el = document.getElementById("connection-status");
    if (!el) return;
    el.className = "statusbar-status";
    el.dataset.tone = tone || "neutral";
    const dot = document.createElement("span");
    dot.className = "statusbar-status-dot";
    dot.setAttribute("aria-hidden", "true");
    const text = document.createElement("span");
    text.textContent = label;
    el.replaceChildren(dot, text);
  }

  function sortScansNewestFirst(list) {
    return (Array.isArray(list) ? list.filter((item) => item && typeof item === "object") : [])
      .slice()
      .sort((a, b) => {
        const timeA = Date.parse(String(a.timestamp || a.started_at || "")) || 0;
        const timeB = Date.parse(String(b.timestamp || b.started_at || "")) || 0;
        if (timeB !== timeA) return timeB - timeA;
        const idA = number(a.id) ?? 0;
        const idB = number(b.id) ?? 0;
        return idB - idA;
      });
  }

  function updateState(state, options = {}) {
    if (!state || typeof state !== "object") throw new Error("BLIP returned an invalid initial state.");
    const preserveMeta = Boolean(options.preserveMeta);
    latestScan = state.latest_scan !== undefined ? (state.latest_scan || null) : (preserveMeta ? latestScan : null);
    devices = Array.isArray(latestScan && latestScan.devices) ? latestScan.devices.slice() : [];
    if (Array.isArray(state.history)) scanHistory = sortScansNewestFirst(state.history);
    else if (!preserveMeta) scanHistory = latestScan ? [latestScan] : [];
    if (state.action_plan !== undefined) actionPlan = state.action_plan || {};
    else if (!preserveMeta) actionPlan = {};
    if (Array.isArray(state.trend_points)) trendPoints = state.trend_points.slice();
    else if (!preserveMeta) trendPoints = [];
    if (state.nicknames && typeof state.nicknames === "object") nicknames = state.nicknames;
    else if (!preserveMeta) nicknames = {};
    if (!preserveMeta || (state.copy && typeof state.copy === "object")) {
      sharedCopy = state.copy && typeof state.copy === "object" ? state.copy : {};
    }
    if (!preserveMeta || Array.isArray(state.glossary)) {
      glossaryItems = Array.isArray(state.glossary) ? state.glossary.slice() : [];
    }
    if (Array.isArray(state.insights)) insights = state.insights;
    else if (!preserveMeta) insights = [];
    if (state.radar_details && typeof state.radar_details === "object") radarDetails = state.radar_details;
    else if (!preserveMeta) radarDetails = {};
    if (state.radar_axes && typeof state.radar_axes === "object") latestRadarAxes = { ...state.radar_axes };
    else if (actionPlan.radar_axes && typeof actionPlan.radar_axes === "object") latestRadarAxes = { ...actionPlan.radar_axes };
    else if (!preserveMeta) latestRadarAxes = {};
    if (state.summary && typeof state.summary === "object") latestSummary = { ...state.summary };
    else if (actionPlan.summary && typeof actionPlan.summary === "object") latestSummary = { ...actionPlan.summary };
    else if (!preserveMeta) latestSummary = {};
    if (state.wan_status && typeof state.wan_status === "object") latestWanStatus = { ...state.wan_status };
    else if (actionPlan.wan_status && typeof actionPlan.wan_status === "object") latestWanStatus = { ...actionPlan.wan_status };
    else if (!preserveMeta) latestWanStatus = {};
    if (Array.isArray(state.security_findings)) backendSecurityFindings = state.security_findings.slice();
    else if (Array.isArray(actionPlan.security_findings)) backendSecurityFindings = actionPlan.security_findings.slice();
    else if (!preserveMeta) backendSecurityFindings = [];
    if (state.network_info && typeof state.network_info === "object") networkInfo = { ...state.network_info };
    else if (!preserveMeta) networkInfo = {};
    if (state.gateway_ip && !networkInfo.gateway_ip) networkInfo.gateway_ip = state.gateway_ip;
    if (state.network_cidr && !networkInfo.subnet) networkInfo.subnet = state.network_cidr;
    if (!preserveMeta || Array.isArray(state.expected_findings)) {
      expectedFindings.clear();
      if (Array.isArray(state.expected_findings)) {
        state.expected_findings.forEach((key) => {
          const cleaned = String(key || "").trim();
          if (cleaned) expectedFindings.add(cleaned);
        });
      }
    }
    if (state.scan_comparison && typeof state.scan_comparison === "object") {
      latestScanComparison = state.scan_comparison;
    } else if (!preserveMeta) {
      latestScanComparison = null;
    }
    const newestEntry = scanHistory[0] || latestScan;
    const nextScanId = newestEntry ? scanKeyOf(newestEntry) : null;
    if (
      options.selectLatestReport
      || !preserveMeta
      || !selectedReportScanId
      || !scanHistory.some((entry) => scanKeyOf(entry) === String(selectedReportScanId))
    ) {
      selectedReportScanId = nextScanId || null;
    }
    selectedReportData = null;
    if (!preserveMeta || state.oui_built !== undefined) {
      ouiBuilt = state.oui_built ? String(state.oui_built) : null;
    }
    if (!preserveMeta || state.oui_count !== undefined) {
      ouiCount = number(state.oui_count) || 0;
    }
    if (!preserveMeta) renderSharedCopy();
    renderRegistryMeta();
    renderAll(latestRadarAxes);
  }

  function renderRegistryMeta() {
    const label = ouiBuilt
      ? `Vendor registry: ${ouiBuilt}${ouiCount ? ` (${ouiCount.toLocaleString()} prefixes)` : ""}`
      : "Vendor registry: Offline";
    setText("oui-registry-meta", label);
    setText("report-oui-built", ouiBuilt || "Offline");
  }

  function renderSharedCopy() {
    const buttons = sharedCopy.buttons || {};
    [
      ["scan-button", buttons.scan_network],
      ["cancel-scan-button", buttons.cancel],
      ["export-pdf-button", buttons.export_pdf],
      ["export-html-button", buttons.export_html],
      ["copy-summary-button", buttons.copy_summary],
      ["live-watch-start", buttons.start],
      ["dashboard-check-button", buttons.check_connection],
      ["security-check-button", buttons.rescan_ports || "Rescan ports"],
    ].forEach(([id, label]) => {
      const target = document.getElementById(id);
      const labelNode = target && (target.querySelector(".action-copy strong") || target.querySelector("span"));
      if (labelNode && label) labelNode.textContent = label;
    });
    const items = Array.isArray(sharedCopy.help_items) ? sharedCopy.help_items : [];
    document.querySelectorAll("#help-popover .help-item").forEach((section, index) => {
      const item = items[index];
      if (!Array.isArray(item)) return;
      [section.querySelector("h3"), section.querySelector("p"), section.querySelector(".help-good-label") || section.querySelector("span")]
        .forEach((node, itemIndex) => {
          if (node && item[itemIndex] !== undefined) node.textContent = String(item[itemIndex]);
        });
    });
  }

  function renderAll(radarAxes) {
    if (radarAxes && typeof radarAxes === "object") {
      latestRadarAxes = { ...radarAxes };
    }
    renderHeader();
    renderScore(latestRadarAxes);
    renderSummaryMetrics();
    renderReadiness();
    renderRadar(latestRadarAxes);
    renderTrend();
    renderInsights();
    renderDevices();
    populateDeviceSelect("live-watch-target", "Select a scanned device", true);
    populateDeviceSelect("security-device", "All devices");
    renderReports();
    renderSecurity();
    updateAlert();
  }

  function renderHeader() {
    setConnectionStatus(latestScan ? "Scan complete" : "Ready to scan", latestScan ? "ok" : "neutral");
    const activeIp = (networkInfo && networkInfo.ip_address) || "—";
    const activeSubnet = (networkInfo && (networkInfo.network_cidr || networkInfo.subnet))
      || (latestScan && (latestScan.subnet || latestScan.network))
      || "—";
    const routerDevice = devices.find(
      (item) => item && (item.device_role === "Main Router" || item.device_type === "router"),
    );
    const gatewayIp = (networkInfo && networkInfo.gateway_ip)
      || (routerDevice && routerDevice.ip_address)
      || "—";
    setText("statusbar-gateway", `Gateway: ${gatewayIp}`);
    setText("network-range", `Local IP: ${activeIp} · Subnet: ${activeSubnet}`);
    const timestamp = latestScan && (latestScan.timestamp || latestScan.started_at);
    setText("last-scan", `Last scan: ${formatDate(timestamp)}`);
    setText(
      "statusbar-device-count",
      latestScan ? `${devices.length} ${pluralize(devices.length, "device")}` : "0 devices",
    );
    const deviceCount = document.getElementById("device-count");
    const deviceCountPill = deviceCount && deviceCount.parentElement;
    const countLabel = latestScan ? `${devices.length} ${devices.length === 1 ? "device" : "devices"} found` : "No scan yet";
    if (deviceCountPill) {
      setPill(deviceCountPill, countLabel, "neutral");
      if (deviceCountPill.lastElementChild) deviceCountPill.lastElementChild.id = "device-count";
    }
    updateToolbarAvailability();
  }

  function resolveDeviceName(device) {
    if (!device || typeof device !== "object") return "Unnamed device";
    for (const field of ["display_name", "nickname", "device_name", "hostname", "vendor", "ip_address"]) {
      const candidate = String(device[field] || "").trim();
      if (!PLACEHOLDER_DEVICE_NAMES.has(candidate.toLowerCase())) {
        return candidate;
      }
    }
    return "Unnamed device";
  }

  function updateToolbarAvailability() {
    const hasScan = Boolean(latestScan);
    const hasReports = Boolean(latestScan || scanHistory.length);
    const downloadBtn = document.getElementById("download-report-button");
    const copyBtn = document.getElementById("copy-summary-button");
    const exportHtmlBtn = document.getElementById("export-html-button");
    const exportPdfBtn = document.getElementById("export-pdf-button");
    const securitySelect = document.getElementById("security-device");
    const securityBtn = document.getElementById("security-check-button");
    if (downloadBtn) downloadBtn.disabled = !hasScan;
    if (copyBtn) copyBtn.disabled = !hasReports;
    if (exportHtmlBtn) exportHtmlBtn.disabled = !hasReports;
    if (exportPdfBtn) {
      exportPdfBtn.disabled = !hasReports;
      exportPdfBtn.classList.toggle("button-primary", hasReports);
      exportPdfBtn.classList.toggle("button-secondary", !hasReports);
    }
    if (securitySelect) securitySelect.disabled = !hasScan;
    if (securityBtn) {
      securityBtn.disabled = !hasScan;
      securityBtn.classList.toggle("button-primary", hasScan);
      securityBtn.classList.toggle("button-secondary", !hasScan);
    }
  }

  function isReachableDevice(device) {
    if (!device || device.host_up === false) return false;
    const status = String(device.status || "").trim().toLowerCase();
    if (status === "unreachable") return false;
    const loss = number(device.packet_loss_pct ?? device.packet_loss);
    return loss === null || loss < 100;
  }

  function scanMaxLatency(scan) {
    if (!scan || typeof scan !== "object") return null;
    if (scan === latestScan && latestSummary && latestSummary.max_latency_ms !== undefined) {
      return number(latestSummary.max_latency_ms);
    }
    const direct = number(scan.max_latency ?? scan.max_latency_ms);
    if (direct !== null) return direct;
    const scanDevices = Array.isArray(scan.devices) ? scan.devices : [];
    const maximums = scanDevices
      .filter(isReachableDevice)
      .map((d) => number(d && (d.max_latency_ms ?? d.max_latency ?? d.avg_latency_ms ?? d.avg_latency ?? d.latency_ms)))
      .filter((v) => v !== null);
    return maximums.length ? Math.max(...maximums) : null;
  }

  function renderMetricValueAndDelta(valId, deltaId, valueText, toneClass, deltaText, deltaClass) {
    const valNode = document.getElementById(valId);
    const deltaNode = document.getElementById(deltaId);
    if (valNode) {
      valNode.textContent = valueText;
      valNode.className = `health-metric-value${toneClass ? ` ${toneClass}` : ""}`;
    }
    if (deltaNode) {
      deltaNode.textContent = deltaText;
      deltaNode.className = `health-metric-delta${deltaClass ? ` ${deltaClass}` : ""}`;
    }
  }

  function renderSummaryMetrics() {
    if (!latestScan) {
      renderMetricValueAndDelta("summary-device-count", "summary-device-delta", "—", "", "—", "");
      renderMetricValueAndDelta("summary-avg-latency", "summary-avg-delta", "—", "", "—", "");
      renderMetricValueAndDelta("summary-max-latency", "summary-max-delta", "—", "", "—", "");
      renderMetricValueAndDelta("summary-packet-loss", "summary-loss-delta", "—", "", "—", "");
      return;
    }

    const comp = latestScanComparison || {};
    const hasPrev = Boolean(comp.has_previous);

    const curDevices = number(latestSummary.device_count) ?? devices.length;
    const newDevicesCount = number(latestSummary.new_devices_count) ?? devices.filter((d) => d && d.is_new).length;
    const devDelta = hasPrev ? number(comp.device_delta) : null;
    let devDeltaText = newDevicesCount > 0 ? `+${newDevicesCount} new` : "First scan";
    let devDeltaClass = newDevicesCount > 0 ? "delta-warn" : "";
    if (devDelta !== null) {
      const diff = Math.round(devDelta);
      if (newDevicesCount > 0) {
        devDeltaText = `${diff > 0 ? `+${diff}` : diff === 0 ? "0" : diff} (${newDevicesCount} new)`;
        devDeltaClass = "delta-warn";
      } else if (diff > 0) {
        devDeltaText = `+${diff} vs prev`;
      } else if (diff < 0) {
        devDeltaText = `${diff} vs prev`;
      } else {
        devDeltaText = "No change";
      }
    }
    renderMetricValueAndDelta("summary-device-count", "summary-device-delta", String(curDevices), "", devDeltaText, devDeltaClass);

    const curAvgRaw = number(comp.current_latency_ms) ?? scanLatencyAverage(latestScan);
    const curAvg = curAvgRaw === null ? null : Math.round(curAvgRaw);
    const latDelta = hasPrev ? number(comp.latency_delta_ms) : null;
    let avgDeltaText = curAvg === null ? "No replies" : "First scan";
    let avgDeltaClass = "";
    if (latDelta !== null) {
      const diff = Math.round(latDelta);
      if (diff > 0) {
        avgDeltaText = `▲ +${diff} ms`;
        avgDeltaClass = "delta-bad";
      } else if (diff < 0) {
        avgDeltaText = `▼ ${Math.abs(diff)} ms`;
        avgDeltaClass = "delta-ok";
      } else {
        avgDeltaText = "No change";
      }
    }
    renderMetricValueAndDelta("summary-avg-latency", "summary-avg-delta", curAvg === null ? "—" : `${curAvg} ms`, "", avgDeltaText, avgDeltaClass);

    const curMaxRaw = number(comp.current_max_latency_ms) ?? scanMaxLatency(latestScan);
    const curMax = curMaxRaw === null ? null : Math.round(curMaxRaw);
    const maxDelta = hasPrev ? number(comp.max_latency_delta_ms) : null;
    let maxDeltaText = curMax === null ? "No replies" : "First scan";
    let maxDeltaClass = "";
    if (maxDelta !== null) {
      const diff = Math.round(maxDelta);
      if (diff > 0) {
        maxDeltaText = `▲ +${diff} ms`;
        maxDeltaClass = "delta-bad";
      } else if (diff < 0) {
        maxDeltaText = `▼ ${Math.abs(diff)} ms`;
        maxDeltaClass = "delta-ok";
      } else {
        maxDeltaText = "No change";
      }
    }
    renderMetricValueAndDelta("summary-max-latency", "summary-max-delta", curMax === null ? "—" : `${curMax} ms`, "", maxDeltaText, maxDeltaClass);

    const curLoss = number(comp.current_loss_pct) ?? scanLossAverage(latestScan);
    const lossDelta = hasPrev ? number(comp.loss_delta_pct) : null;
    let lossDeltaText = curLoss === null ? "No replies" : "First scan";
    let lossDeltaClass = "";
    if (lossDelta !== null) {
      const diff = Number(lossDelta.toFixed(1));
      if (diff > 0) {
        lossDeltaText = `▲ +${formatNumber(diff)}%`;
        lossDeltaClass = "delta-bad";
      } else if (diff < 0) {
        lossDeltaText = `▼ ${formatNumber(Math.abs(diff))}%`;
        lossDeltaClass = "delta-ok";
      } else {
        lossDeltaText = "No change";
      }
    }
    renderMetricValueAndDelta("summary-packet-loss", "summary-loss-delta", curLoss === null ? "—" : `${formatNumber(curLoss)}%`, "", lossDeltaText, lossDeltaClass);
  }

  function scoreValue() {
    return number(actionPlan.health && actionPlan.health.score)
      ?? number(latestScan && latestScan.health_score);
  }

  function scoreBand(score, explicitLabel = null, explicitTone = null) {
    const num = number(score);
    if (num === null) {
      return { label: "Not scanned", tone: "neutral", ringColor: "var(--track)", capped: false };
    }
    const toneColor = (t) => (t === "ok" ? "var(--ok-solid)" : t === "warn" ? "var(--warn-solid)" : "var(--bad-solid)");
    if (explicitLabel && explicitTone) {
      return {
        label: String(explicitLabel),
        tone: String(explicitTone),
        ringColor: toneColor(String(explicitTone)),
        capped: String(explicitLabel) === "Fair" && num >= 75,
      };
    }
    if (num >= 90) return { label: "Excellent", tone: "ok", ringColor: "var(--ok-solid)", capped: false };
    if (num >= 75) return { label: "Good", tone: "ok", ringColor: "var(--ok-solid)", capped: false };
    if (num >= 50) return { label: "Fair", tone: "warn", ringColor: "var(--warn-solid)", capped: false };
    return { label: "Poor", tone: "bad", ringColor: "var(--bad-solid)", capped: false };
  }

  function driverNavigationTarget(axisKey) {
    if (axisKey === "device_health") return "devices";
    if (axisKey === "security") return "security";
    return "ping-test";
  }

  function buildVerdictSentence(_axes) {
    if (actionPlan.health && actionPlan.health.verdict) {
      return String(actionPlan.health.verdict);
    }
    return "All connection and security checks look steady.";
  }

  function renderScore(axes) {
    const score = scoreValue();
    const scoreElement = document.getElementById("health-score");
    const ring = document.getElementById("health-ring-progress");
    const scoreBox = document.querySelector(".score-value");
    const scoreCard = document.querySelector(".score-card");
    const deltaChip = document.getElementById("health-delta-chip");
    const verdictLine = document.getElementById("health-verdict");
    if (!scoreCard || !scoreElement || !ring) return;

    if (score === null) {
      scoreCard.classList.add("is-empty");
      scoreCard.dataset.scoreTone = "neutral";
      scoreElement.textContent = "—";
      ring.setAttribute("stroke-dashoffset", String(RING_CIRCUMFERENCE));
      if (scoreBox) scoreBox.setAttribute("aria-label", "No network health score yet");
      setText("health-label", "Not scanned");
      if (deltaChip) deltaChip.hidden = true;
      if (verdictLine) {
        verdictLine.textContent = "Run a scan to score speed, stability, and device health.";
      }
      return;
    }

    scoreCard.classList.remove("is-empty");
    const target = Math.round(clamp(score, 0, 100));
    const axesSource = axes && typeof axes === "object" ? axes : latestRadarAxes;
    const band = scoreBand(
      target,
      (actionPlan.health && actionPlan.health.label) || (latestScan && latestScan.health_label),
      (actionPlan.health && actionPlan.health.tone) || (latestScan && latestScan.health_tone),
    );
    scoreCard.dataset.scoreTone = band.tone;
    if (scoreBox) scoreBox.setAttribute("aria-label", `Network health score ${target} out of 100, ${band.label}`);
    setText("health-label", band.label);

    let scoreDelta = null;
    if (latestScanComparison && latestScanComparison.has_previous && latestScanComparison.score_delta !== null) {
      scoreDelta = Math.round(Number(latestScanComparison.score_delta));
    } else {
      const latestKey = scanKeyOf(latestScan);
      const currentIdx = scanHistory.findIndex((entry) => scanKeyOf(entry) === latestKey);
      const prevEntry = currentIdx >= 0 && currentIdx + 1 < scanHistory.length
        ? scanHistory[currentIdx + 1]
        : (scanHistory.length > 1 ? scanHistory[1] : null);
      const prevScoreVal = prevEntry ? number(prevEntry.health_score) : null;
      if (prevScoreVal !== null) {
        scoreDelta = target - Math.round(clamp(prevScoreVal, 0, 100));
      }
    }

    if (deltaChip) {
      deltaChip.hidden = false;
      if (scoreDelta === null) {
        deltaChip.dataset.deltaTone = "neutral";
        deltaChip.textContent = "First scan. Run another to see changes.";
      } else if (scoreDelta > 0) {
        deltaChip.dataset.deltaTone = "ok";
        deltaChip.textContent = `▲ +${scoreDelta} since last scan`;
      } else if (scoreDelta < 0) {
        deltaChip.dataset.deltaTone = "bad";
        deltaChip.textContent = `▼ ${Math.abs(scoreDelta)} since last scan`;
      } else {
        deltaChip.dataset.deltaTone = "neutral";
        deltaChip.textContent = "▬ No change since last scan";
      }
    }

    if (verdictLine) {
      verdictLine.textContent = buildVerdictSentence(axesSource);
    }

    const start = number(scoreElement.textContent) || 0;
    const started = performance.now();
    const duration = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 850;
    function tick(now) {
      const progress = duration ? Math.min(1, (now - started) / duration) : 1;
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = Math.round(start + (target - start) * eased);
      scoreElement.textContent = String(current);
      ring.setAttribute("stroke-dashoffset", String(RING_CIRCUMFERENCE * (1 - current / 100)));
      if (progress < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function buildReadinessBadge(label, tone) {
    const badge = document.createElement("span");
    badge.className = "readiness-badge";
    badge.dataset.tone = tone || "neutral";
    const dot = document.createElement("span");
    dot.className = "readiness-badge-dot";
    dot.setAttribute("aria-hidden", "true");
    const text = document.createElement("span");
    text.textContent = label;
    badge.append(dot, text);
    return badge;
  }

  function renderReadiness() {
    const list = document.getElementById("readiness-list");
    const countNode = document.getElementById("readiness-summary-count");
    const rootCauseNode = document.getElementById("readiness-root-cause");
    if (!list) return;
    const readiness = actionPlan.health && actionPlan.health.activity_readiness;

    if (!latestScan || !readiness) {
      if (countNode) countNode.textContent = "Not checked";
      if (rootCauseNode) rootCauseNode.hidden = true;
      list.replaceChildren();
      READINESS.forEach((item) => {
        const row = document.createElement("div");
        row.className = "readiness-row";
        const copy = document.createElement("div");
        copy.className = "readiness-row-copy";
        const name = document.createElement("span");
        name.className = "readiness-name";
        name.textContent = item.label;
        const reason = document.createElement("span");
        reason.className = "readiness-reason";
        reason.textContent = `Needs under ${item.latencyLimit} ms and ≤${item.lossLimit}% loss.`;
        copy.append(name, reason);
        row.append(copy, buildReadinessBadge("Not checked", "neutral"));
        list.append(row);
      });
      return;
    }

    const avgLat = scanLatencyAverage(latestScan);
    const avgLoss = scanLossAverage(latestScan);
    const statusOrder = { "Not ready": 0, Limited: 1, Ready: 2 };
    const entries = READINESS.map((item, idx) => {
      const entry = readiness[item.key] || {};
      const status = String(entry.status || "Not ready");
      const cause = String(entry.cause || (avgLoss !== null && avgLoss > item.lossLimit ? "loss" : "latency"));
      const fallbackReason = avgLat === null
        ? `No reachable replies yet (needs under ${item.latencyLimit} ms).`
        : `Needs under ${item.latencyLimit} ms, you have ${Math.round(avgLat)} ms.`;
      return {
        idx,
        label: item.label,
        status,
        cause,
        reason: String(entry.reason || fallbackReason),
        rank: statusOrder[status] !== undefined ? statusOrder[status] : 1,
      };
    }).sort((a, b) => a.rank - b.rank || a.idx - b.idx);

    const readyCount = entries.filter((item) => item.status === "Ready").length;
    if (countNode) countNode.textContent = `${readyCount} of ${entries.length} ready`;

    list.replaceChildren();
    entries.forEach((item) => {
      const row = document.createElement("div");
      row.className = "readiness-row";
      const copy = document.createElement("div");
      copy.className = "readiness-row-copy";
      const name = document.createElement("span");
      name.className = "readiness-name";
      name.textContent = item.label;
      const reason = document.createElement("span");
      reason.className = "readiness-reason";
      reason.textContent = item.reason;
      copy.append(name, reason);
      row.append(copy, buildReadinessBadge(item.status, statusStyle(item.status).tone));
      list.append(row);
    });

    if (rootCauseNode) {
      const failing = entries.filter((item) => item.status !== "Ready");
      if (failing.length >= 2) {
        const wanFails = failing.filter((item) => item.cause === "wan").length;
        const dnsFails = failing.filter((item) => item.cause === "dns").length;
        const latencyFails = failing.filter((item) => item.cause === "latency").length;
        const lossFails = failing.filter((item) => item.cause === "loss").length;
        const offlineFails = failing.filter((item) => item.cause === "offline").length;
        const total = entries.length;
        if (wanFails >= 2) {
          rootCauseNode.textContent = "No internet connection (LAN only) blocks online activities.";
          rootCauseNode.hidden = false;
        } else if (dnsFails >= 2) {
          rootCauseNode.textContent = "DNS resolution failed; websites are unreachable by name.";
          rootCauseNode.hidden = false;
        } else if (latencyFails >= 2) {
          rootCauseNode.textContent = `Slow replies affect ${latencyFails} of ${total} activities.`;
          rootCauseNode.hidden = false;
        } else if (lossFails >= 2) {
          rootCauseNode.textContent = `Packet loss affects ${lossFails} of ${total} activities.`;
          rootCauseNode.hidden = false;
        } else if (offlineFails >= 2) {
          rootCauseNode.textContent = `Unreachable devices block ${offlineFails} of ${total} activities.`;
          rootCauseNode.hidden = false;
        } else {
          rootCauseNode.hidden = true;
        }
      } else {
        rootCauseNode.hidden = true;
      }
    }
  }

  function renderRadar(axes) {
    const target = document.getElementById("radar-chart");
    const factorsList = document.getElementById("score-factors-list");
    const source = axes && typeof axes === "object" ? axes : {};
    const values = AXES.map((axis) => latestScan ? number(source[axis.key]) : null);
    const hasScores = Boolean(latestScan && values.every((value) => value !== null));
    const cx = 180;
    const cy = 110;
    const radius = 74;
    const angle = (index) => -Math.PI / 2 + index * Math.PI * 2 / AXES.length;
    const point = (index, value) => ({
      x: cx + Math.cos(angle(index)) * radius * clamp(value, 0, 100) / 100,
      y: cy + Math.sin(angle(index)) * radius * clamp(value, 0, 100) / 100,
    });
    const pointString = (points) => points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const grids = [20, 40, 60, 80, 100].map((level) => {
      const stroke = level === 100 ? "var(--border-strong)" : "var(--hairline)";
      const opacity = level === 100 ? "0.5" : "1";
      return `<polygon points="${pointString(AXES.map((_, index) => point(index, level)))}" fill="none" stroke="${stroke}" stroke-opacity="${opacity}" stroke-width="1"></polygon>`;
    }).join("");
    const spokes = AXES.map((_, index) => {
      const end = point(index, 100);
      return `<line x1="${cx}" y1="${cy}" x2="${end.x.toFixed(1)}" y2="${end.y.toFixed(1)}" stroke="var(--hairline)"></line>`;
    }).join("");
    const labelCoords = [
      { x: 180, y: 18, anchor: "middle" },
      { x: 260, y: 82, anchor: "start" },
      { x: 232, y: 184, anchor: "start" },
      { x: 128, y: 184, anchor: "end" },
      { x: 100, y: 82, anchor: "end" },
    ];
    const axisLabels = AXES.map((axis, index) => {
      const pos = labelCoords[index];
      const val = values[index];
      const clampedVal = val === null ? null : Math.round(clamp(val, 0, 100));
      const detail = radarDetails[axis.key];
      const summary = latestScan && detail && detail.summary
        ? String(detail.summary)
        : (AXIS_FALLBACK_TOOLTIPS[axis.key] || "");
      const tip = clampedVal === null
        ? `${axis.label}: ${summary}`
        : `${axis.label}: ${clampedVal}% — ${summary}`;
      const labelText = clampedVal === null ? axis.label : `${axis.label} ${clampedVal}%`;
      const fill = hasScores ? "var(--text-secondary)" : "var(--text-muted)";
      const vertexPt = hasScores ? point(index, val) : point(index, 100);
      const dotMarkup = hasScores
        ? `<circle class="radar-vertex-dot" cx="${vertexPt.x.toFixed(1)}" cy="${vertexPt.y.toFixed(1)}" r="3.25" fill="var(--primary)" stroke="var(--card)" stroke-width="1.5"></circle>`
        : "";
      return `<g class="radar-vertex-hit" tabindex="0" data-tooltip="${escapeHtml(tip)}"><circle cx="${vertexPt.x.toFixed(1)}" cy="${vertexPt.y.toFixed(1)}" r="16" fill="transparent"></circle>${dotMarkup}<text x="${pos.x}" y="${pos.y}" fill="${fill}" font-size="11" font-weight="500" text-anchor="${pos.anchor}">${escapeHtml(labelText)}</text></g>`;
    }).join("");
    let scorePolygon = "";
    if (hasScores) {
      const vertices = values.map((value, index) => point(index, value));
      scorePolygon = `<polygon points="${pointString(vertices)}" fill="var(--primary-soft)" stroke="var(--primary)" stroke-width="1.75" stroke-linejoin="round"></polygon>`;
    }
    if (target) {
      target.classList.toggle("is-empty", !hasScores);
      target.innerHTML = `<svg viewBox="0 0 360 208" role="img" aria-labelledby="radar-title-svg radar-desc-svg"><title id="radar-title-svg">Five-axis network health radar chart</title><desc id="radar-desc-svg">${hasScores ? "Network health scores from zero to one hundred." : "Empty pentagon grid for network health scores."}</desc>${grids}${spokes}${scorePolygon}${axisLabels}</svg>`;
      target.setAttribute("aria-label", hasScores ? "Five-axis network health radar chart" : "Empty five-axis network health radar chart");
    }

    if (factorsList) {
      factorsList.replaceChildren();
      if (!hasScores) {
        const empty = document.createElement("p");
        empty.className = "score-drivers-empty";
        empty.textContent = "Run a scan to inspect factor scores and real measurements.";
        factorsList.append(empty);
        return;
      }

      const sorted = AXES.map((axis, idx) => {
        const raw = number(source[axis.key]);
        const score = raw === null ? 0 : Math.round(clamp(raw, 0, 100));
        const detail = radarDetails[axis.key];
        const summary = detail && detail.summary
          ? String(detail.summary)
          : (AXIS_FALLBACK_TOOLTIPS[axis.key] || "");
        return { idx, key: axis.key, label: axis.label, score, summary };
      }).sort((a, b) => a.score - b.score || a.idx - b.idx);

      sorted.forEach((item) => {
        const band = scoreBand(item.score);
        const targetPage = driverNavigationTarget(item.key);
        const row = document.createElement("button");
        row.type = "button";
        row.className = "score-factor-row";
        row.dataset.tone = band.tone;

        const top = document.createElement("div");
        top.className = "score-factor-top";
        const name = document.createElement("span");
        name.className = "score-factor-name";
        name.textContent = item.label;
        const track = document.createElement("span");
        track.className = "score-factor-track";
        const fill = document.createElement("i");
        fill.style.width = `${item.score}%`;
        track.append(fill);
        const pct = document.createElement("span");
        pct.className = "score-factor-pct";
        pct.textContent = `${item.score}%`;
        top.append(name, track, pct);

        const desc = document.createElement("span");
        desc.className = "score-factor-detail";
        desc.textContent = item.summary;

        row.append(top, desc);
        row.addEventListener("click", () => navigateToPage(targetPage));
        factorsList.append(row);
      });
    }
  }

  function trendPointLatency(item) {
    const itemDirect = number(item && (item.avg_latency ?? item.avg_latency_ms));
    if (itemDirect !== null) return itemDirect;
    const scanId = item && item.scan_id;
    const matched = scanHistory.find((entry) => entry && entry.scan_id === scanId)
      || (latestScan && latestScan.scan_id === scanId ? latestScan : null);
    return matched ? scanLatencyAverage(matched) : null;
  }

  function renderTrend() {
    const target = document.getElementById("trend-chart");
    const comparisonPanel = document.getElementById("trend-comparison-panel");
    if (!target) return;

    const points = trendPoints
      .map((item) => ({
        score: number(item.score),
        latency: trendPointLatency(item),
        timestamp: item.timestamp || "",
        scan_id: item.scan_id,
      }))
      .filter((item) => item.score !== null)
      .sort((a, b) => String(a.timestamp).localeCompare(String(b.timestamp)))
      .slice(-16);

    const current = scoreValue() ?? (points.length ? points[points.length - 1].score : null);
    const currentScanId = latestScan && latestScan.scan_id;
    const alreadyPresent = currentScanId
      ? points.some((p) => p.scan_id === currentScanId)
      : (points.length && points[points.length - 1].score === current);
    if (current !== null && (!points.length || !alreadyPresent)) {
      points.push({
        score: current,
        latency: scanLatencyAverage(latestScan),
        timestamp: (latestScan && (latestScan.timestamp || latestScan.started_at)) || "",
        scan_id: latestScan && latestScan.scan_id,
      });
    }

    const hasPrevious = points.length > 1;
    const previousButton = document.querySelector('[data-trend-mode="previous"]');
    if (previousButton) previousButton.disabled = !hasPrevious;
    if (!hasPrevious && trendMode === "previous") trendMode = "typical";
    document.querySelectorAll("[data-trend-mode]").forEach((button) => {
      const active = button.dataset.trendMode === trendMode;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });

    const usePrevious = trendMode === "previous" && hasPrevious;
    const comparison = usePrevious ? points[points.length - 2].score : TYPICAL_SCORE;
    const comparisonLabel = usePrevious ? "Previous scan" : "Typical home network";
    setText("trend-comparison-label", `${comparisonLabel}: ${Math.round(comparison)}`);

    const rawWidth = target.clientWidth;
    const rawHeight = target.clientHeight;
    if (rawWidth <= 0 || rawHeight <= 0) return;
    const width = Math.max(260, Math.floor(rawWidth));
    const height = Math.max(170, Math.floor(rawHeight));
    lastTrendWidth = rawWidth;
    lastTrendHeight = rawHeight;

    const latencyPoints = points.map((p) => p.latency).filter((v) => v !== null);
    const hasLatencySeries = latencyPoints.length > 0;
    const left = 36;
    const right = hasLatencySeries ? width - 44 : width - 16;
    const top = 16;
    const bottom = height - 24;
    const yScore = (value) => bottom - clamp(value, 0, 100) * (bottom - top) / 100;
    const latMax = Math.max(100, ...latencyPoints, 120);
    const latAxisMax = Math.ceil(latMax / 50) * 50;
    const yLatency = (value) => bottom - clamp(value / latAxisMax, 0, 1) * (bottom - top);

    const grid = [0, 25, 50, 75, 100].map((value) => {
      const yPos = yScore(value);
      const latTick = hasLatencySeries ? Math.round((value / 100) * latAxisMax) : null;
      const rightLabel = hasLatencySeries
        ? `<text x="${right + 6}" y="${(yPos + 3).toFixed(1)}" fill="var(--text-tertiary)" font-size="10">${latTick}ms</text>`
        : "";
      return `<line x1="${left}" y1="${yPos.toFixed(1)}" x2="${right}" y2="${yPos.toFixed(1)}" stroke="var(--hairline)"></line><text x="6" y="${(yPos + 3).toFixed(1)}" fill="var(--text-tertiary)" font-size="10">${value}</text>${rightLabel}`;
    }).join("");

    if (!points.length) {
      target.innerHTML = `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="Empty score trend chart with score axes"><title>Health score &amp; latency trend</title>${grid}<line x1="${left}" y1="${yScore(TYPICAL_SCORE).toFixed(1)}" x2="${right}" y2="${yScore(TYPICAL_SCORE).toFixed(1)}" stroke="var(--chart-secondary)" stroke-width="1.5" stroke-dasharray="6 5"></line><text x="${left}" y="${height - 7}" fill="var(--text-tertiary)" font-size="11">Earlier</text><text x="${right}" y="${height - 7}" fill="var(--text-tertiary)" font-size="11" text-anchor="end">Latest</text></svg><div class="live-chart-empty-hint"><span>Scan history and latency trend appear after scanning</span></div>`;
      target.setAttribute("aria-label", "Empty score trend chart with typical home benchmark");
      return;
    }

    const plotWidth = Math.max(40, right - left);
    const coords = points.map((item, index) => ({
      ...item,
      x: points.length === 1 ? left + plotWidth / 2 : left + index * plotWidth / (points.length - 1),
      y: yScore(item.score),
      latY: item.latency !== null ? yLatency(item.latency) : null,
    }));
    const line = coords.length === 1
      ? [{ x: left, y: coords[0].y }, { x: right, y: coords[0].y }]
      : coords;
    const path = smoothPath(line);
    const area = `${path} L ${line[line.length - 1].x.toFixed(1)} ${bottom} L ${line[0].x.toFixed(1)} ${bottom} Z`;

    const latSegments = [];
    let currentLatSeg = [];
    coords.forEach((pt) => {
      if (pt.latY === null) {
        if (currentLatSeg.length) latSegments.push(currentLatSeg);
        currentLatSeg = [];
      } else {
        currentLatSeg.push({ x: pt.x, y: pt.latY });
      }
    });
    if (currentLatSeg.length) latSegments.push(currentLatSeg);
    const latPaths = latSegments.map((seg) =>
      seg.length > 1
        ? `<path d="${smoothPath(seg)}" fill="none" stroke="var(--warn-solid)" stroke-width="1.75" stroke-opacity="0.85" stroke-linecap="round"></path>`
        : ""
    ).join("");
    const latDots = coords
      .filter((pt) => pt.latY !== null)
      .map((pt) => `<circle cx="${pt.x.toFixed(1)}" cy="${pt.latY.toFixed(1)}" r="2.75" fill="var(--warn-solid)" stroke="var(--card)" stroke-width="1"></circle>`)
      .join("");

    const dots = coords.map((item) =>
      `<circle cx="${item.x.toFixed(1)}" cy="${item.y.toFixed(1)}" r="3.5" fill="var(--primary)" stroke="var(--card)" stroke-width="1.5"></circle>`
    ).join("");

    const endLabels = [coords[0], coords[coords.length - 1]].map((item, index) =>
      `<text x="${index ? right : left}" y="${height - 7}" text-anchor="${index ? "end" : "start"}" fill="var(--text-tertiary)" font-size="11">${escapeHtml(item.timestamp ? formatDate(item.timestamp) : "Scan")}</text>`
    ).join("");

    target.innerHTML = `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="trend-svg-title trend-svg-desc"><title id="trend-svg-title">Health score &amp; latency trend</title><desc id="trend-svg-desc">Recent health scores compared with ${escapeHtml(comparisonLabel)} at ${Math.round(comparison)}.</desc><defs><linearGradient id="trend-score-gradient" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="var(--primary)" stop-opacity=".22"></stop><stop offset="100%" stop-color="var(--primary)" stop-opacity=".02"></stop></linearGradient></defs>${grid}<line x1="${left}" y1="${yScore(comparison).toFixed(1)}" x2="${right}" y2="${yScore(comparison).toFixed(1)}" stroke="var(--chart-secondary)" stroke-width="1.5" stroke-dasharray="6 5"></line><path d="${area}" fill="url(#trend-score-gradient)"></path><path d="${path}" fill="none" stroke="var(--primary)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path>${latPaths}${latDots}${dots}<line class="trend-crosshair" x1="0" y1="${top}" x2="0" y2="${bottom}" stroke="var(--text-tertiary)" stroke-width="1" stroke-dasharray="3 3" visibility="hidden"></line><circle class="trend-focus-dot" cx="0" cy="0" r="4.5" fill="var(--primary)" stroke="var(--card)" stroke-width="2" visibility="hidden"></circle>${endLabels}</svg><div class="live-chart-readout" hidden></div>`;
    target.setAttribute("aria-label", "Health score and latency trend chart");

    const svg = target.querySelector("svg");
    const crosshair = target.querySelector(".trend-crosshair");
    const focusDot = target.querySelector(".trend-focus-dot");
    const readout = target.querySelector(".live-chart-readout");
    if (svg && coords.length) {
      svg.addEventListener("mousemove", (event) => {
        const svgRect = svg.getBoundingClientRect();
        const relX = event.clientX - svgRect.left;
        let nearest = coords[0];
        let bestDist = Math.abs(relX - nearest.x);
        for (let i = 1; i < coords.length; i += 1) {
          const dist = Math.abs(relX - coords[i].x);
          if (dist < bestDist) {
            bestDist = dist;
            nearest = coords[i];
          }
        }
        crosshair.setAttribute("x1", nearest.x.toFixed(1));
        crosshair.setAttribute("x2", nearest.x.toFixed(1));
        crosshair.setAttribute("visibility", "visible");
        focusDot.setAttribute("cx", nearest.x.toFixed(1));
        focusDot.setAttribute("cy", nearest.y.toFixed(1));
        focusDot.setAttribute("visibility", "visible");

        const latText = nearest.latency === null ? "" : ` · ${formatNumber(nearest.latency)} ms`;
        const dateText = nearest.timestamp ? ` · ${formatShortTime(nearest.timestamp)}` : "";
        readout.textContent = `Score ${Math.round(nearest.score)}${latText}${dateText}`;
        readout.hidden = false;
        const tipWidth = readout.offsetWidth || 130;
        const tipLeft = clamp(nearest.x - tipWidth / 2, 8, Math.max(8, width - tipWidth - 8));
        const tipTop = clamp(nearest.y - 32, 6, Math.max(6, bottom - 28));
        readout.style.transform = `translate(${Math.round(tipLeft)}px, ${Math.round(tipTop)}px)`;
      });
      svg.addEventListener("mouseleave", () => {
        crosshair.setAttribute("visibility", "hidden");
        focusDot.setAttribute("visibility", "hidden");
        readout.hidden = true;
      });
    }
  }

  function smoothPath(points) {
    if (!points.length) return "";
    let path = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
    for (let i = 1; i < points.length; i += 1) {
      const before = points[i - 1];
      const current = points[i];
      const dx = (current.x - before.x) / 3;
      path += ` C ${(before.x + dx).toFixed(1)} ${before.y.toFixed(1)}, ${(current.x - dx).toFixed(1)} ${current.y.toFixed(1)}, ${current.x.toFixed(1)} ${current.y.toFixed(1)}`;
    }
    return path;
  }

  function renderInsights() {
    const list = document.getElementById("insights-list");
    const emptyState = document.getElementById("insights-empty-state");
    const stateLabel = document.getElementById("insights-state");
    const hasScan = Boolean(latestScan);
    emptyState.hidden = hasScan;
    list.hidden = !hasScan;
    if (!hasScan) {
      if (stateLabel) {
        stateLabel.textContent = "";
        stateLabel.hidden = true;
      }
      return;
    }
    list.replaceChildren();
    const messages = Array.isArray(insights) && insights.length
      ? insights.slice(0, 5)
      : ["No notable connection or security concerns were identified."];
    let worstTone = "ok";
    messages.forEach((message) => {
      const text = String(message);
      const lower = text.toLowerCase();
      const tone = /unreachable|did not respond|high-risk/.test(lower) ? "bad"
        : /loss|elevated|slow|new device/.test(lower) ? "warn"
          : /healthy|no action|no connection|responding quickly/.test(lower) ? "ok" : "neutral";
      if (tone === "bad") worstTone = "bad";
      else if (tone === "warn" && worstTone !== "bad") worstTone = "warn";
      const row = document.createElement("li");
      row.className = `insight-row insight-${tone}`;
      const glyph = document.createElement("span");
      glyph.className = "insight-symbol";
      glyph.innerHTML = icon(tone === "bad" ? "x-circle" : tone === "warn" ? "alert-triangle" : tone === "ok" ? "check-circle" : "info-circle");
      const copy = document.createElement("span");
      copy.textContent = text;
      row.append(glyph, copy);
      list.append(row);
    });
    if (stateLabel) {
      stateLabel.textContent = `${messages.length} ${messages.length === 1 ? "finding" : "findings"}`;
      stateLabel.hidden = false;
    }
  }

  function getFocusableElements(container) {
    if (!container) return [];
    const selector = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    return Array.from(container.querySelectorAll(selector)).filter((el) => {
      if (el.hidden) return false;
      const style = window.getComputedStyle(el);
      return style.display !== "none" && style.visibility !== "hidden";
    });
  }

  function trapTabFocus(container, event) {
    if (event.key !== "Tab") return;
    const focusables = getFocusableElements(container);
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey) {
      if (document.activeElement === first || !container.contains(document.activeElement)) {
        event.preventDefault();
        last.focus();
      }
    } else if (document.activeElement === last || !container.contains(document.activeElement)) {
      event.preventDefault();
      first.focus();
    }
  }

  function positionHelpPopover(trigger, popover) {
    if (!trigger || !popover) return;
    const margin = 12;
    const gap = 8;
    const rect = trigger.getBoundingClientRect();
    const popRect = popover.getBoundingClientRect();
    let left = rect.right - popRect.width;
    left = clamp(left, margin, Math.max(margin, window.innerWidth - popRect.width - margin));
    let top = rect.bottom + gap;
    let placement = "bottom";
    if (top + popRect.height > window.innerHeight - margin && rect.top - popRect.height - gap >= margin) {
      top = rect.top - popRect.height - gap;
      placement = "top";
    }
    top = clamp(top, margin, Math.max(margin, window.innerHeight - popRect.height - margin));
    popover.style.left = `${Math.round(left)}px`;
    popover.style.top = `${Math.round(top)}px`;
    popover.dataset.placement = placement;

    const arrow = popover.querySelector(".mac-popover-arrow");
    if (arrow) {
      const anchorCenter = rect.left + rect.width / 2;
      const arrowLeft = clamp(anchorCenter - left - 5, 14, Math.max(14, popRect.width - 24));
      arrow.style.left = `${Math.round(arrowLeft)}px`;
      if (placement === "top") {
        arrow.style.top = "";
        arrow.style.bottom = "-6px";
      } else {
        arrow.style.bottom = "";
        arrow.style.top = "-6px";
      }
    }
  }

  function openHelpPopover(trigger) {
    const popover = document.getElementById("help-popover");
    if (!popover) return;
    hideTooltip();
    if (!popover.hidden) {
      closeHelpPopover(true);
      return;
    }
    lastFocusedHelpTrigger = trigger || document.activeElement;
    popover.hidden = false;
    positionHelpPopover(trigger || document.getElementById("radar-help-button"), popover);
    document.querySelectorAll("[data-help-open]").forEach((btn) => btn.setAttribute("aria-expanded", "true"));
    const closeBtn = popover.querySelector("[data-help-close]");
    if (closeBtn) closeBtn.focus();
  }

  function closeHelpPopover(restoreFocus = true) {
    const popover = document.getElementById("help-popover");
    if (!popover || popover.hidden) return;
    popover.hidden = true;
    document.querySelectorAll("[data-help-open]").forEach((btn) => btn.setAttribute("aria-expanded", "false"));
    if (restoreFocus && lastFocusedHelpTrigger && typeof lastFocusedHelpTrigger.focus === "function" && lastFocusedHelpTrigger.isConnected) {
      lastFocusedHelpTrigger.focus();
    }
    lastFocusedHelpTrigger = null;
  }

  function closeAlertDialog(confirmed) {
    const dialog = document.getElementById("alert-dialog");
    const resolver = activeAlertResolver;
    activeAlertResolver = null;
    if (dialog && dialog.open) dialog.close();
    if (lastFocusedAlertTrigger && typeof lastFocusedAlertTrigger.focus === "function" && lastFocusedAlertTrigger.isConnected) {
      lastFocusedAlertTrigger.focus();
    }
    lastFocusedAlertTrigger = null;
    if (typeof resolver === "function") resolver(Boolean(confirmed));
  }

  function openAlertDialog({
    title = "Notice",
    message = "",
    tone = "warn",
    confirmLabel = "OK",
    cancelLabel = "",
    destructive = false,
  }) {
    const dialog = document.getElementById("alert-dialog");
    if (!dialog) return Promise.resolve(false);
    if (activeAlertResolver) closeAlertDialog(false);
    hideTooltip();
    closeHelpPopover(false);
    lastFocusedAlertTrigger = document.activeElement;
    const safeTone = ["warn", "bad", "info"].includes(tone) ? tone : "warn";
    const iconBox = document.getElementById("alert-dialog-icon");
    if (iconBox) {
      iconBox.className = `alert-dialog-icon is-${safeTone}`;
      iconBox.innerHTML = icon(
        safeTone === "bad" ? "x-circle" : safeTone === "info" ? "info-circle" : "alert-triangle",
      );
    }
    setText("alert-dialog-title", title);
    setText("alert-dialog-message", message);
    const confirmBtn = document.getElementById("alert-dialog-confirm");
    const cancelBtn = document.getElementById("alert-dialog-cancel");
    if (confirmBtn) {
      confirmBtn.textContent = confirmLabel || "OK";
      confirmBtn.classList.toggle("button-destructive", Boolean(destructive));
      confirmBtn.classList.toggle("button-primary", !destructive);
    }
    if (cancelBtn) {
      cancelBtn.hidden = !cancelLabel;
      if (cancelLabel) cancelBtn.textContent = cancelLabel;
    }
    if (!dialog.open) dialog.showModal();
    if (confirmBtn) confirmBtn.focus();
    return new Promise((resolve) => {
      activeAlertResolver = resolve;
    });
  }

  function navigateToPage(name) {
    const target = document.querySelector(`[data-page="${name}"]`);
    if (!target) return;
    hideTooltip();
    closeHelpPopover(false);
    if (name !== "devices") closeDeviceInspector(false);
    setText("topbar-page-title", PAGE_TITLES[name] || "Dashboard");
    document.querySelectorAll("[data-page]").forEach((page) => { page.hidden = page !== target; });
    document.querySelectorAll(".toolbar-group[data-toolbar-pages]").forEach((group) => {
      const targets = String(group.dataset.toolbarPages || "").split(/\s+/);
      group.hidden = !targets.includes(name);
    });
    document.querySelectorAll(".nav-link[data-page-target]").forEach((button) => {
      const active = button.dataset.pageTarget === name;
      button.classList.toggle("is-active", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    const mainContent = document.getElementById("main-content");
    if (mainContent) mainContent.scrollTop = 0;
    updateAlert();
    if (name === "dashboard") requestAnimationFrame(() => renderTrend());
    if (name === "devices") requestAnimationFrame(refreshDeviceTruncationTooltips);
    if (name === "ping-test") requestAnimationFrame(() => renderLiveChart());
  }

  function deviceKey(device) {
    if (!device) return "";
    const mac = String(device.mac_address || "").trim().toUpperCase().replace(/-/g, ":");
    if (/^([0-9A-F]{2}:){5}[0-9A-F]{2}$/.test(mac)) return mac;
    return String(device.ip_address || "").trim();
  }

  function inspectedDevice() {
    if (!inspectedDeviceKey) return null;
    return devices.find((item) => deviceKey(item) === inspectedDeviceKey) || null;
  }

  function sortFieldValue(device, key) {
    if (key === "hostname") return String(device.nickname || device.hostname || device.ip_address || "");
    if (key === "avg_latency_ms") return device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms;
    if (key === "max_latency_ms") return device.max_latency_ms ?? device.max_latency;
    if (key === "packet_loss_pct") return device.packet_loss_pct ?? device.packet_loss;
    if (key === "status") {
      const s = String(device.status || "").toLowerCase();
      return s === "unreachable" ? 0 : s === "slow" ? 1 : 2;
    }
    return device[key] ?? "";
  }

  function syncDeviceSortControls() {
    const select = document.getElementById("device-sort");
    if (select && Array.from(select.options).some((option) => option.value === sortKey)) {
      select.value = sortKey;
    }
    document.querySelectorAll(".th-sort").forEach((button) => {
      const active = button.dataset.sortKey === sortKey;
      button.classList.toggle("is-active", active);
      const th = button.closest("th");
      if (th) {
        th.setAttribute("aria-sort", active ? (sortDirection === "desc" ? "descending" : "ascending") : "none");
      }
      if (active) button.dataset.sortDir = sortDirection;
      else delete button.dataset.sortDir;
    });
  }

  function refreshDeviceTruncationTooltips() {
    document.querySelectorAll("#device-rows .device-name, #device-rows .device-subname, #device-rows .vendor-text, #device-rows .mono-cell").forEach((element) => {
      const fullText = element.dataset.fullText || "";
      const truncated = Boolean(fullText) && element.scrollWidth > element.clientWidth + 1;
      if (truncated) {
        element.dataset.tooltip = fullText;
        element.tabIndex = 0;
      } else {
        delete element.dataset.tooltip;
        element.removeAttribute("tabindex");
      }
    });
  }

  function matchesDeviceFilter(device) {
    if (deviceFilter === "all") return true;
    if (deviceFilter === "new") return Boolean(device.is_new);
    const loss = number(device.packet_loss_pct ?? device.packet_loss) ?? 0;
    const status = String(device.status || (loss >= 100 ? "Unreachable" : "Healthy")).trim().toLowerCase();
    return status === deviceFilter;
  }

  function renderDevices() {
    const body = document.getElementById("device-rows");
    const template = document.getElementById("device-row-template");
    const searchInput = document.getElementById("device-search");
    const search = searchInput ? searchInput.value.trim().toLowerCase() : "";
    syncDeviceSortControls();
    const visible = devices.filter((device) => {
      if (!matchesDeviceFilter(device)) return false;
      if (!search) return true;
      return [device.nickname, device.hostname, device.vendor, device.device_role, device.device_type, device.ip_address, device.mac_address, device.status]
        .join(" ").toLowerCase().includes(search);
    });
    visible.sort((a, b) => {
      const rawA = sortFieldValue(a, sortKey);
      const rawB = sortFieldValue(b, sortKey);
      const left = number(rawA);
      const right = number(rawB);
      let comparison;
      if (left !== null && right !== null) comparison = left - right;
      else if (left !== null) comparison = -1;
      else if (right !== null) comparison = 1;
      else comparison = String(rawA || "").localeCompare(String(rawB || ""), undefined, { numeric: true, sensitivity: "base" });
      return sortDirection === "desc" ? -comparison : comparison;
    });
    body.replaceChildren();
    if (!visible.length) {
      const row = document.createElement("tr");
      row.className = "empty-table-row";
      const cell = document.createElement("td");
      cell.colSpan = 9;
      if (devices.length) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        const heading = document.createElement("strong");
        heading.textContent = "No matching devices";
        const description = document.createElement("span");
        description.textContent = "Try clearing the search box or choosing a different filter.";
        empty.append(heading, description);
        cell.append(empty);
      } else {
        const stage = document.createElement("div");
        stage.className = "empty-state-stage devices-empty-stage";
        stage.innerHTML = `<div class="device-placeholder-rows" aria-hidden="true">${Array.from({ length: 4 }, () => `<div class="device-placeholder-row">${"<i></i>".repeat(8)}</div>`).join("")}</div>`;
        const overlay = document.createElement("div");
        overlay.className = "empty-state-overlay";
        const marker = document.createElement("span");
        marker.className = "empty-state-icon";
        marker.setAttribute("aria-hidden", "true");
        marker.innerHTML = icon("devices");
        const heading = document.createElement("strong");
        heading.textContent = latestScan ? "No devices responded" : "Your devices appear after a scan";
        const description = document.createElement("span");
        description.textContent = "Scan your local network to view connected devices.";
        const scanButton = document.createElement("button");
        scanButton.className = "button button-secondary button-empty-scan";
        scanButton.type = "button";
        scanButton.dataset.emptyScan = "";
        scanButton.innerHTML = `<span>${latestScan ? "Scan again" : "Scan network"}</span>`;
        overlay.append(marker, heading, description, scanButton);
        stage.append(overlay);
        cell.append(stage);
      }
      row.append(cell);
      body.append(row);
      return;
    }
    const typeLabels = {
      router: "Router",
      laptop: "Computer",
      phone: "Phone",
      tv: "TV / Media",
      iot: "Smart device",
      devices: "Local",
    };
    visible.forEach((device) => {
      const row = template.content.firstElementChild.cloneNode(true);
      const ip = String(device.ip_address || "");
      const mac = String(device.mac_address || "");
      const key = deviceKey(device);
      row.dataset.ip = ip;
      row.dataset.mac = mac;
      row.dataset.deviceKey = key;
      row.setAttribute("role", "button");
      row.tabIndex = 0;
      const isSelected = Boolean(inspectedDeviceKey && key === inspectedDeviceKey);
      row.classList.toggle("is-selected", isSelected);

      const cells = row.querySelectorAll("td");
      const average = number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms);
      const maximum = number(device.max_latency_ms ?? device.max_latency);
      const loss = number(device.packet_loss_pct ?? device.packet_loss);
      const status = String(device.status || (loss !== null && loss >= 100 ? "Unreachable" : "Healthy"));
      const style = statusStyle(status);
      setPill(cells[0].querySelector(".status-pill"), status, style.tone);

      const identity = cells[1].querySelector(".device-identity");
      const nameNode = identity.querySelector(".device-name");
      const subNode = identity.querySelector(".device-subname");
      const badge = identity.querySelector(".new-device-badge");
      const nicknameText = device.nickname ? String(device.nickname).trim() : "";
      const rawHostname = String(device.hostname || "").trim();
      const hostnameText = !PLACEHOLDER_DEVICE_NAMES.has(rawHostname.toLowerCase()) ? rawHostname : "";
      const displayName = resolveDeviceName(device);
      nameNode.textContent = displayName;
      nameNode.dataset.fullText = displayName;
      if (nicknameText && hostnameText && nicknameText !== hostnameText) {
        subNode.hidden = false;
        subNode.textContent = `(${hostnameText})`;
        subNode.dataset.fullText = hostnameText;
      } else {
        subNode.hidden = true;
        subNode.textContent = "";
      }
      badge.hidden = !device.is_new;

      cells[2].textContent = ip || "—";
      cells[3].textContent = mac || "—";
      cells[3].dataset.fullText = mac || "";

      const rawVendor = String(device.vendor || "").trim();
      const vendorText = !PLACEHOLDER_DEVICE_NAMES.has(rawVendor.toLowerCase()) ? rawVendor : "Unidentified vendor";
      const vendorSpan = cells[4].querySelector(".vendor-text");
      vendorSpan.textContent = vendorText;
      vendorSpan.dataset.fullText = vendorText;

      const rawType = String(device.device_type || "").toLowerCase();
      const type = ["router", "laptop", "phone", "tv", "iot"].includes(rawType) ? rawType : "devices";
      cells[5].querySelector(".device-type-cell").textContent = typeLabels[type] || "Local";
      cells[6].querySelector(".device-role-cell").textContent = String(device.device_role || "Local Device");

      const range = cells[7].querySelector(".latency-range");
      const fill = cells[7].querySelector(".latency-range-fill");
      const marker = cells[7].querySelector(".latency-range-marker");
      const rangeLabel = cells[7].querySelector(".latency-range-label");
      if (average === null) {
        range.classList.add("is-unreachable");
        if (fill) {
          fill.style.width = "0%";
          fill.dataset.tone = "neutral";
        }
        marker.hidden = true;
        rangeLabel.textContent = "—";
        range.setAttribute("aria-label", "No latency measurement available");
      } else {
        const latTone = average >= 100 ? "bad" : average >= 50 ? "warn" : "ok";
        const pct = clamp(average / 200 * 100, 3, 97);
        range.classList.remove("is-unreachable");
        if (fill) {
          fill.style.width = `${pct}%`;
          fill.dataset.tone = latTone;
        }
        marker.hidden = false;
        marker.dataset.tone = latTone;
        marker.style.left = `${pct}%`;
        const avgRounded = Math.round(average);
        const maxRounded = maximum !== null ? Math.round(maximum) : null;
        rangeLabel.textContent = maxRounded !== null && maxRounded !== avgRounded
          ? `${avgRounded} / ${maxRounded} ms`
          : `${avgRounded} ms`;
        range.setAttribute("aria-label", `Average latency ${avgRounded} milliseconds; maximum ${maxRounded ?? avgRounded} milliseconds`);
      }

      cells[8].textContent = loss === null ? "—" : `${formatNumber(loss)}%`;

      row.setAttribute(
        "aria-label",
        `${displayName}${device.is_new ? ", new device" : ""}, ${ip || "no IP address"}, ${status}. Click or press Enter to inspect.`,
      );
      row.addEventListener("click", () => {
        if (window.getSelection && window.getSelection().toString().trim()) return;
        openDeviceInspector(device, row);
      });
      row.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openDeviceInspector(device, row);
          return;
        }
        if (event.key === "ArrowDown" && row.nextElementSibling) {
          event.preventDefault();
          row.nextElementSibling.focus();
        } else if (event.key === "ArrowUp" && row.previousElementSibling) {
          event.preventDefault();
          row.previousElementSibling.focus();
        }
      });
      body.append(row);
    });
    const activeInspected = inspectedDevice();
    if (activeInspected) renderDeviceInspector(activeInspected);
    requestAnimationFrame(refreshDeviceTruncationTooltips);
  }

  function openDeviceInspector(device, triggerRow) {
    if (!device) return;
    const inspector = document.getElementById("device-inspector");
    if (!inspector) return;
    inspectedDeviceKey = deviceKey(device);
    inspectorReturnFocusTarget = triggerRow || document.activeElement;
    inspector.hidden = false;
    document.querySelectorAll("#device-rows tr[data-device-key]").forEach((row) => {
      row.classList.toggle("is-selected", row.dataset.deviceKey === inspectedDeviceKey);
    });
    renderDeviceInspector(device);
    fetchInspectorHistory(device);
  }

  function closeDeviceInspector(restoreFocus = true) {
    const inspector = document.getElementById("device-inspector");
    if (!inspector || inspector.hidden) return;
    inspector.hidden = true;
    inspectedDeviceKey = "";
    document.querySelectorAll("#device-rows tr.is-selected").forEach((row) => row.classList.remove("is-selected"));
    if (restoreFocus && inspectorReturnFocusTarget && typeof inspectorReturnFocusTarget.focus === "function" && inspectorReturnFocusTarget.isConnected) {
      inspectorReturnFocusTarget.focus();
    }
    inspectorReturnFocusTarget = null;
  }

  function localDeviceHistoryEntries(device) {
    const targetMac = String(device.mac_address || "").trim().toUpperCase().replace(/-/g, ":");
    const hasMac = /^([0-9A-F]{2}:){5}[0-9A-F]{2}$/.test(targetMac);
    const targetIp = String(device.ip_address || "").trim();
    const entries = [];
    for (const scan of scanHistory) {
      const scanDevices = Array.isArray(scan && scan.devices) ? scan.devices : [];
      const matched = scanDevices.find((item) => {
        if (!item) return false;
        const m = String(item.mac_address || "").trim().toUpperCase().replace(/-/g, ":");
        if (hasMac && m === targetMac) return true;
        return !hasMac && String(item.ip_address || "").trim() === targetIp;
      });
      if (!matched) continue;
      entries.push({
        scan_id: scan.scan_id,
        timestamp: scan.timestamp || scan.started_at || "",
        avg_latency_ms: matched.avg_latency_ms ?? matched.avg_latency ?? matched.latency_ms,
        max_latency_ms: matched.max_latency_ms ?? matched.max_latency,
        packet_loss_pct: matched.packet_loss_pct ?? matched.packet_loss,
        status: matched.status || "Healthy",
      });
      if (entries.length >= 10) break;
    }
    return entries;
  }

  async function fetchInspectorHistory(device) {
    const key = deviceKey(device);
    if (!key) return;
    renderInspectorHistory(deviceHistoryCache.get(key) || localDeviceHistoryEntries(device));
    try {
      const bridge = window.pywebview && window.pywebview.api;
      if (!bridge || typeof bridge.get_device_history !== "function") return;
      const result = await bridge.get_device_history(key, 12);
      if (result && result.status === "ok" && Array.isArray(result.entries)) {
        deviceHistoryCache.set(key, result.entries);
        if (inspectedDeviceKey === key) renderInspectorHistory(result.entries);
      }
    } catch (_error) {
      // Keep local scanHistory fallback seamlessly.
    }
  }

  function renderInspectorHistory(entries) {
    const container = document.getElementById("inspector-history-list");
    if (!container) return;
    container.replaceChildren();
    if (!Array.isArray(entries) || !entries.length) {
      const empty = document.createElement("p");
      empty.className = "inspector-muted";
      empty.textContent = "No scan history records for this device yet.";
      container.append(empty);
      return;
    }
    entries.slice(0, 8).forEach((entry) => {
      const row = document.createElement("div");
      row.className = "inspector-history-row";
      const time = document.createElement("span");
      time.className = "inspector-history-time";
      time.textContent = formatDate(entry.timestamp);
      const avg = number(entry.avg_latency_ms);
      const max = number(entry.max_latency_ms);
      const loss = number(entry.packet_loss_pct);
      const metrics = document.createElement("span");
      metrics.className = "inspector-history-metrics";
      metrics.textContent = avg === null
        ? `Timeout${loss !== null ? ` · ${formatNumber(loss)}%` : ""}`
        : `${Math.round(avg)} ms${max !== null ? ` / max ${Math.round(max)} ms` : ""}${loss ? ` · ${formatNumber(loss)}%` : ""}`;
      row.append(time, metrics);
      container.append(row);
    });
  }

  function renderInspectorPorts(device) {
    const list = document.getElementById("inspector-ports-list");
    const statePill = document.getElementById("inspector-ports-state");
    if (!list) return;
    const ip = String(device.ip_address || "");
    const hasCached = securityResults.has(ip);
    const savedPorts = Array.isArray(device.open_ports) ? normalizePorts(device.open_ports) : [];
    const ports = hasCached
      ? securityResults.get(ip)
      : ((isReachableDevice(device) && Array.isArray(device.open_ports)) || savedPorts.length ? savedPorts : null);
    list.replaceChildren();
    if (inspectorPendingPortIp && inspectorPendingPortIp === ip) {
      setPill(statePill, "Scanning", "info");
      const scanningMsg = document.createElement("p");
      scanningMsg.className = "inspector-muted";
      scanningMsg.textContent = `Checking common TCP ports on ${ip}…`;
      list.append(scanningMsg);
      return;
    }
    if (ports === null) {
      setPill(statePill, "Not scanned", "neutral");
      const msg = document.createElement("p");
      msg.className = "inspector-muted";
      msg.textContent = "Run Rescan ports to inspect open services on this device.";
      list.append(msg);
      return;
    }
    if (!ports.length) {
      setPill(statePill, "None open", "ok");
      const msg = document.createElement("p");
      msg.className = "inspector-muted";
      msg.textContent = "No common open ports detected.";
      list.append(msg);
      return;
    }
    const items = ports.map((port) => {
      const devDetail = Array.isArray(device.open_port_details)
        ? device.open_port_details.find((entry) => number(entry && entry.port) === port)
        : null;
      const findingDetail = !devDetail
        ? backendSecurityFindings.find((entry) => entry && entry.kind === "port" && entry.ip_address === ip && number(entry.port) === port)
        : null;
      const service = (devDetail && devDetail.service)
        || (findingDetail && findingDetail.title ? String(findingDetail.title).replace(/\s+open\s+on\s+.+$/i, "") : "Open service");
      const risk = (devDetail && devDetail.risk) || (findingDetail && findingDetail.severity) || "Info";
      return { port, service, risk };
    }).sort((a, b) => riskRank(a.risk) - riskRank(b.risk) || a.port - b.port);
    const hasConcern = items.some((item) => item.risk === "High" || item.risk === "Medium");
    setPill(statePill, `${items.length} open`, hasConcern ? "warn" : "neutral");
    items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "inspector-port-row";
      const label = document.createElement("strong");
      label.textContent = `${item.service} · Port ${item.port}`;
      const pill = document.createElement("span");
      const tone = item.risk === "High" ? "bad" : item.risk === "Medium" ? "warn" : "info";
      setPill(pill, item.risk, tone);
      row.append(label, pill);
      list.append(row);
    });
  }

  function renderDeviceInspector(device) {
    if (!device) return;
    const rawType = String(device.device_type || "").toLowerCase();
    const type = ["router", "laptop", "phone", "tv", "iot"].includes(rawType) ? rawType : "devices";
    const typeNames = {
      router: "Router",
      laptop: "Computer",
      phone: "Phone",
      tv: "TV / Media",
      iot: "Smart device",
      devices: "Local device",
    };
    const iconBox = document.getElementById("inspector-type-icon");
    if (iconBox) iconBox.innerHTML = icon(type);
    const displayName = resolveDeviceName(device);
    setText("inspector-title", displayName);
    const status = String(device.status || "Healthy");
    setPill(document.getElementById("inspector-status-pill"), status, statusStyle(status).tone);

    const input = document.getElementById("inspector-nickname-input");
    if (input && document.activeElement !== input) {
      input.value = String(device.nickname || "");
    }
    setText("inspector-nickname-status", "");

    const vendorInput = document.getElementById("inspector-vendor-input");
    const vendorClearBtn = document.getElementById("inspector-vendor-clear");
    const vendorHint = document.getElementById("inspector-vendor-hint");
    if (vendorInput && document.activeElement !== vendorInput) {
      vendorInput.value = String(device.vendor_override || "");
    }
    if (vendorClearBtn) vendorClearBtn.hidden = !Boolean(device.vendor_override);
    if (vendorHint) {
      vendorHint.hidden = !Boolean(device.randomized_mac);
      vendorHint.textContent = "Private Wi-Fi address — device rotates its MAC for privacy";
    }
    setText("inspector-vendor-status", "");

    const details = document.getElementById("inspector-details");
    if (details) {
      details.replaceChildren();
      const average = number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms);
      const maximum = number(device.max_latency_ms ?? device.max_latency);
      const loss = number(device.packet_loss_pct ?? device.packet_loss);
      const rawHostname = String(device.hostname || "").trim();
      const hostnameDisplay = !PLACEHOLDER_DEVICE_NAMES.has(rawHostname.toLowerCase()) ? rawHostname : "—";
      const rawVendor = String(device.vendor || "").trim();
      const vendorDisplay = !PLACEHOLDER_DEVICE_NAMES.has(rawVendor.toLowerCase()) ? rawVendor : "Unidentified vendor";
      [
        ["Hostname", hostnameDisplay, false],
        ["IP address", device.ip_address || "—", true],
        ["MAC address", device.mac_address || "—", true],
        ["Vendor", vendorDisplay, false],
        ["Type", typeNames[type] || "Local device", false],
        ["Role", device.device_role || "Local Device", false],
        ["Avg latency", formatMs(average), false],
        ["Max latency", formatMs(maximum), false],
        ["Packet loss", loss === null ? "—" : `${formatNumber(loss)}%`, false],
        ["Discovery", device.is_new ? "New this scan" : "Known device", false],
      ].forEach(([label, val, mono]) => {
        const row = document.createElement("div");
        row.className = "inspector-detail-row";
        const dt = document.createElement("dt");
        dt.textContent = label;
        const dd = document.createElement("dd");
        if (mono) dd.className = "is-mono";
        dd.textContent = String(val);
        row.append(dt, dd);
        details.append(row);
      });
    }
    const scanBtn = document.getElementById("inspector-scan-ports");
    if (scanBtn) {
      const busy = Boolean(inspectorPendingPortIp && inspectorPendingPortIp === String(device.ip_address || ""));
      scanBtn.disabled = busy;
    }
    renderInspectorPorts(device);
  }

  async function saveInspectorNickname(event) {
    event.preventDefault();
    const device = inspectedDevice();
    if (!device) return;
    const rawMac = String(device.mac_address || "").trim();
    if (!/^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$/i.test(rawMac)) {
      openAlertDialog({
        title: "Device cannot be renamed",
        message: "This device has no valid MAC address recorded yet, so a persistent nickname cannot be saved.",
        tone: "warn",
        confirmLabel: "OK",
      });
      return;
    }
    const input = document.getElementById("inspector-nickname-input");
    const button = document.getElementById("inspector-nickname-save");
    const status = document.getElementById("inspector-nickname-status");
    const nickname = input ? input.value.trim() : "";
    button.disabled = true;
    status.textContent = "Saving…";
    try {
      const result = await getBridge().rename_device(rawMac, nickname);
      if (!result || result.status !== "saved") throw new Error(result && result.message || "Could not save nickname.");
      const canonicalMac = String(result.mac_address || rawMac).trim().toUpperCase().replace(/-/g, ":");
      const updatedNickname = typeof result.nickname === "string" ? result.nickname : nickname;
      inspectedDeviceKey = canonicalMac;
      updateState(result, { preserveMeta: true });
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
      status.textContent = updatedNickname ? "Saved." : "Nickname cleared.";
    } catch (error) {
      status.textContent = error.message || "Could not save nickname.";
    } finally {
      button.disabled = false;
    }
  }

  async function saveInspectorVendor(overrideValue = null) {
    const device = inspectedDevice();
    if (!device) return;
    const rawMac = String(device.mac_address || "").trim();
    if (!/^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$/i.test(rawMac)) {
      openAlertDialog({
        title: "Vendor cannot be saved",
        message: "This device has no valid MAC address recorded yet, so a persistent vendor cannot be saved.",
        tone: "warn",
        confirmLabel: "OK",
      });
      return;
    }
    const input = document.getElementById("inspector-vendor-input");
    const saveBtn = document.getElementById("inspector-vendor-save");
    const clearBtn = document.getElementById("inspector-vendor-clear");
    const status = document.getElementById("inspector-vendor-status");
    const nextVendor = typeof overrideValue === "string"
      ? overrideValue
      : (input ? input.value.trim() : "");
    if (saveBtn) saveBtn.disabled = true;
    if (clearBtn) clearBtn.disabled = true;
    if (status) status.textContent = "Saving…";
    try {
      const result = await getBridge().set_device_vendor(rawMac, nextVendor);
      if (!result || result.status !== "saved") throw new Error(result && result.message || "Could not save vendor.");
      const canonicalMac = String(result.mac_address || rawMac).trim().toUpperCase().replace(/-/g, ":");
      const savedVendor = typeof result.vendor === "string" ? result.vendor : nextVendor;
      inspectedDeviceKey = canonicalMac;
      updateState(result, { preserveMeta: true });
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
      if (status) status.textContent = savedVendor ? "Saved." : "Vendor override cleared.";
    } catch (error) {
      if (status) status.textContent = error.message || "Could not save vendor.";
    } finally {
      if (saveBtn) saveBtn.disabled = false;
      if (clearBtn) clearBtn.disabled = false;
    }
  }

  function openNicknameEditor(device) {
    const rawMac = String(device.mac_address || "").trim();
    if (!/^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$/i.test(rawMac)) {
      openAlertDialog({
        title: "Device cannot be renamed",
        message: "This device has no valid MAC address recorded yet, so a persistent nickname cannot be saved.",
        tone: "warn",
        confirmLabel: "OK",
      });
      return;
    }
    lastFocusedNicknameTrigger = document.activeElement;
    pendingNicknameDevice = device;
    const input = document.getElementById("nickname-input");
    document.getElementById("nickname-status").textContent = "";
    input.value = String(device.nickname || "");
    document.getElementById("nickname-modal").showModal();
    input.focus();
    input.select();
  }

  async function saveNickname(event) {
    event.preventDefault();
    if (!pendingNicknameDevice) return;
    const button = document.getElementById("nickname-save-button");
    const message = document.getElementById("nickname-status");
    const nickname = document.getElementById("nickname-input").value.trim();
    const savedMac = String(pendingNicknameDevice.mac_address || "");
    button.disabled = true;
    message.textContent = "Saving name…";
    try {
      const result = await getBridge().rename_device(savedMac, nickname);
      if (!result || result.status !== "saved") throw new Error(result && result.message || "The device name could not be saved.");
      const canonicalMac = String(result.mac_address || savedMac).trim().toUpperCase().replace(/-/g, ":");
      document.getElementById("nickname-modal").close();
      updateState(result, { preserveMeta: true });
      const restoredRow = Array.from(document.querySelectorAll("#device-rows tr[data-mac]"))
        .find((row) => String(row.dataset.mac || "").toUpperCase() === canonicalMac);
      if (restoredRow) restoredRow.focus();
    } catch (error) {
      message.textContent = error.message || "The device name could not be saved.";
    } finally {
      button.disabled = false;
    }
  }

  function populateDeviceSelect(id, placeholder, preferRouter = false) {
    const select = document.getElementById(id);
    if (!select) return;
    const current = select.value;
    const mainRouter = preferRouter
      ? devices.find((device) => String(device.device_role || "").toLowerCase() === "main router" && device.ip_address)
        || devices.find((device) => device.device_type === "router" && device.ip_address)
      : null;
    const orderedDevices = mainRouter
      ? [mainRouter, ...devices.filter((device) => device !== mainRouter)]
      : devices;
    select.replaceChildren(new Option(placeholder, ""));
    let hasMainRouterOption = false;
    orderedDevices.forEach((device) => {
      if (device.ip_address) {
        const nicknameText = device.nickname ? String(device.nickname).trim() : "";
        const hostnameText = device.hostname && device.hostname !== "Unknown" ? String(device.hostname).trim() : "";
        const vendorText = device.vendor && device.vendor !== "Unknown Vendor" ? String(device.vendor).trim() : "";
        const roleText = device.device_role ? String(device.device_role).trim() : "";
        const isRouter = device === mainRouter;
        const rawName = nicknameText || hostnameText || vendorText || roleText || device.ip_address;
        let label = `${rawName} · ${device.ip_address}`;
        if (preferRouter && isRouter) {
          hasMainRouterOption = true;
          label = rawName.toLowerCase() === "main router" || rawName === device.ip_address
            ? `Main Router · ${device.ip_address}`
            : `Main Router · ${rawName} (${device.ip_address})`;
        }
        select.add(new Option(label, device.ip_address));
      }
    });
    const fallbackGateway = preferRouter && !hasMainRouterOption && networkInfo && networkInfo.gateway_ip
      ? String(networkInfo.gateway_ip).trim()
      : "";
    if (fallbackGateway) {
      select.add(new Option(`Main Router · ${fallbackGateway}`, fallbackGateway), 1);
      hasMainRouterOption = true;
    }
    if (current && Array.from(select.options).some((option) => option.value === current)) {
      select.value = current;
    } else if (mainRouter && mainRouter.ip_address) {
      select.value = mainRouter.ip_address;
    } else if (fallbackGateway) {
      select.value = fallbackGateway;
    }
    if (id === "live-watch-target" && !liveHistory.length) {
      renderLiveChart();
    }
  }

  function scanKeyOf(scan) {
    if (!scan || typeof scan !== "object") return "";
    const key = scan.scan_id ?? scan.id ?? "";
    return key === null || key === undefined ? "" : String(key);
  }

  function scanLatencyAverage(scan) {
    if (!scan || typeof scan !== "object") return null;
    if (scan === latestScan && latestSummary && latestSummary.avg_latency_ms !== undefined) {
      return number(latestSummary.avg_latency_ms);
    }
    const direct = number(scan.avg_latency ?? scan.avg_latency_ms);
    if (direct !== null) return direct;
    const scanDevices = Array.isArray(scan.devices) ? scan.devices : [];
    const latencies = scanDevices
      .filter(isReachableDevice)
      .map((d) => number(d && (d.avg_latency_ms ?? d.avg_latency ?? d.latency_ms)))
      .filter((v) => v !== null);
    return latencies.length
      ? latencies.reduce((sum, value) => sum + value, 0) / latencies.length
      : null;
  }

  function scanLossAverage(scan) {
    if (!scan || typeof scan !== "object") return null;
    if (scan === latestScan && latestSummary && latestSummary.packet_loss_pct !== undefined) {
      return number(latestSummary.packet_loss_pct);
    }
    const direct = number(scan.packet_loss ?? scan.packet_loss_pct);
    if (direct !== null) return direct;
    const scanDevices = Array.isArray(scan.devices) ? scan.devices : [];
    const losses = scanDevices
      .map((d) => {
        if (!isReachableDevice(d)) return 100;
        return number(d && (d.packet_loss_pct ?? d.packet_loss)) ?? 0;
      });
    return losses.length
      ? losses.reduce((sum, value) => sum + value, 0) / losses.length
      : null;
  }

  function countRiskyDevices(list) {
    if (list === devices && latestSummary && latestSummary.risk_count !== undefined) {
      return number(latestSummary.risk_count) ?? 0;
    }
    return (Array.isArray(list) ? list : []).filter((device) => {
      const status = String(device.status || "").toLowerCase();
      const details = Array.isArray(device.open_port_details) ? device.open_port_details : [];
      const hasRiskyPort = details.some((item) => item && item.risk && item.risk !== "Info");
      return status === "slow" || status === "unreachable" || hasRiskyPort;
    }).length;
  }

  function scrubUnknownDeviceNames(text, scanDevices) {
    let cleaned = String(text || "");
    if (!/\bUnknown\b/i.test(cleaned)) return cleaned;
    const list = Array.isArray(scanDevices) ? scanDevices : devices;
    for (const dev of list) {
      const ip = String(dev && dev.ip_address || "").trim();
      if (!ip) continue;
      if (cleaned.includes(ip)) {
        const resolved = resolveDeviceName(dev);
        cleaned = cleaned.replace(new RegExp(`\\bUnknown\\s*(?=\\(${ip.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&")}\\))`, "gi"), `${resolved} `);
      }
    }
    return cleaned.replace(/\bUnknown device\b/gi, "Unnamed device").replace(/\bUnknown\b/g, "Unnamed device");
  }

  function buildLocalReportSnapshot(scan) {
    if (!scan || typeof scan !== "object") return null;
    const scanDevices = Array.isArray(scan.devices) ? scan.devices : [];
    const key = scanKeyOf(scan);
    const idx = scanHistory.findIndex((entry) => scanKeyOf(entry) === key);
    const prevEntry = idx >= 0 && idx + 1 < scanHistory.length ? scanHistory[idx + 1] : null;
    const currentScore = number(scan.health_score) ?? (scan === latestScan ? scoreValue() : null);
    const prevScore = prevEntry ? number(prevEntry.health_score) : null;
    const currentLat = scanLatencyAverage(scan);
    const prevLat = prevEntry ? scanLatencyAverage(prevEntry) : null;
    const currentLoss = scanLossAverage(scan);
    const newCount = scanDevices.filter((d) => d && d.is_new).length;
    let comparisonText = newCount
      ? `First recorded scan · ${newCount} new ${pluralize(newCount, "device")}`
      : "First recorded baseline scan.";
    if (prevEntry) {
      const parts = [];
      if (currentScore !== null && prevScore !== null) {
        const delta = Math.round(currentScore) - Math.round(prevScore);
        parts.push(`Score ${delta > 0 ? `+${delta}` : delta}`);
      }
      parts.push(`${newCount} new ${pluralize(newCount, "device")}`);
      if (currentLat !== null && prevLat !== null) {
        const latDelta = Math.round(currentLat) - Math.round(prevLat);
        parts.push(`${latDelta > 0 ? "+" : ""}${latDelta} ms avg latency`);
      }
      comparisonText = parts.join(" · ");
    } else if (scan === latestScan && latestScanComparison && latestScanComparison.summary_text) {
      comparisonText = String(latestScanComparison.summary_text);
    }
    const localActions = scan === latestScan && Array.isArray(actionPlan.top_actions)
      ? actionPlan.top_actions
      : [];
    const healthObj = scan === latestScan && actionPlan.health && typeof actionPlan.health === "object"
      ? actionPlan.health
      : {
          score: currentScore,
          label: scan.health_label || undefined,
          tone: scan.health_tone || undefined,
        };
    return {
      status: "ok",
      scan,
      stats: {
        device_count: scanDevices.length,
        average_latency_ms: currentLat,
        average_packet_loss: currentLoss,
        risk_count: scan === latestScan && latestSummary.risk_count !== undefined
          ? number(latestSummary.risk_count)
          : countRiskyDevices(scanDevices),
      },
      action_plan: {
        health: healthObj,
        top_actions: localActions,
      },
      comparison: {
        has_previous: Boolean(prevEntry || (scan === latestScan && latestScanComparison && latestScanComparison.has_previous)),
        summary_text: comparisonText,
      },
      network_info: {
        ip_address: (networkInfo && networkInfo.ip_address) || "",
        subnet: scan.subnet || scan.network || (networkInfo && networkInfo.subnet) || "",
        gateway_ip: (networkInfo && networkInfo.gateway_ip) || "",
      },
    };
  }

  function renderReportsSparkline() {
    const container = document.getElementById("reports-sparkline");
    const meta = document.getElementById("reports-sparkline-meta");
    if (!container) return;
    const points = scanHistory
      .slice(0, 16)
      .map((entry) => ({
        score: number(entry.health_score) ?? (entry === latestScan ? scoreValue() : null),
        ts: String(entry.timestamp || entry.started_at || ""),
      }))
      .filter((item) => item.score !== null)
      .reverse();
    if (!points.length) {
      container.innerHTML = "";
      if (meta) meta.textContent = "No scores yet";
      return;
    }
    const scores = points.map((p) => clamp(p.score, 0, 100));
    const minScore = Math.min(...scores);
    const maxScore = Math.max(...scores);
    if (meta) {
      meta.textContent = points.length === 1
        ? `${Math.round(scores[0])} / 100`
        : `${Math.round(minScore)}–${Math.round(maxScore)} range`;
    }
    const w = 240;
    const h = 44;
    const padX = 4;
    const padY = 6;
    const spanY = Math.max(20, maxScore - minScore);
    const coords = points.map((pt, idx) => {
      const x = points.length === 1
        ? w / 2
        : padX + (idx / (points.length - 1)) * (w - padX * 2);
      const norm = (clamp(pt.score, 0, 100) - Math.max(0, minScore - 5)) / Math.max(25, spanY + 10);
      const y = h - padY - clamp(norm, 0, 1) * (h - padY * 2);
      return { x, y };
    });
    const linePath = coords.map((p, idx) => `${idx === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath = coords.length > 1
      ? `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${(h - 2).toFixed(1)} L${coords[0].x.toFixed(1)},${(h - 2).toFixed(1)} Z`
      : "";
    const dots = coords.map((p, idx) => {
      const isLast = idx === coords.length - 1;
      return `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${isLast ? 3 : 2}" fill="var(--primary)"></circle>`;
    }).join("");
    container.innerHTML = `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">${areaPath ? `<path d="${areaPath}" fill="var(--primary-soft)"></path>` : ""}<path d="${linePath}" fill="none" stroke="var(--primary)" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"></path>${dots}</svg>`;
  }

  function renderReportHistoryList() {
    const list = document.getElementById("report-history-list");
    const countNode = document.getElementById("report-history-count");
    if (!list) return;
    const entries = scanHistory.length ? scanHistory : (latestScan ? [latestScan] : []);
    if (countNode) {
      countNode.textContent = `${entries.length} ${pluralize(entries.length, "scan")}`;
    }
    const primarySubnet = String((entries[0] && (entries[0].subnet || entries[0].network)) || "").trim();
    list.replaceChildren();
    entries.forEach((entry) => {
      const entryKey = scanKeyOf(entry);
      const isActive = entryKey && selectedReportScanId !== null
        ? entryKey === String(selectedReportScanId)
        : entry === entries[0];
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `history-row-btn${isActive ? " is-active" : ""}`;
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(isActive));

      const topRow = document.createElement("div");
      topRow.className = "history-row-top";
      const timestamp = document.createElement("strong");
      timestamp.className = "history-row-time";
      timestamp.textContent = formatCompactDate(entry.timestamp || entry.started_at);

      const rawScore = number(entry.health_score) ?? (entry === latestScan ? scoreValue() : null);
      const band = scoreBand(rawScore, entry.health_label || null, entry.health_tone || null);
      const scoreSpan = document.createElement("span");
      scoreSpan.className = "history-score";
      const scoreDot = document.createElement("span");
      scoreDot.className = "history-score-dot";
      scoreDot.dataset.tone = band.tone;
      scoreDot.setAttribute("aria-hidden", "true");
      scoreSpan.append(
        scoreDot,
        document.createTextNode(rawScore === null ? "— / 100" : `${Math.round(clamp(rawScore, 0, 100))} / 100`),
      );
      topRow.append(timestamp, scoreSpan);

      const entryDevices = Array.isArray(entry.devices) ? entry.devices : [];
      const avgLatency = scanLatencyAverage(entry);
      const latencyText = avgLatency === null ? "— ms" : `${Math.round(avgLatency)} ms`;
      const entrySubnet = String(entry.subnet || entry.network || "").trim();
      const subParts = [`${entryDevices.length} ${pluralize(entryDevices.length, "device")}`, latencyText];
      if (entrySubnet && primarySubnet && entrySubnet !== primarySubnet) {
        subParts.push(entrySubnet);
      }
      const subRow = document.createElement("span");
      subRow.className = "history-row-sub";
      subRow.textContent = subParts.join(" · ");

      btn.append(topRow, subRow);
      btn.addEventListener("click", () => {
        if (entryKey) selectReportScan(entryKey);
      });
      li.append(btn);
      list.append(li);
    });
  }

  function renderReportDevicesSummary(scanDevices) {
    const tbody = document.getElementById("report-devices-rows");
    const meta = document.getElementById("report-devices-meta");
    if (!tbody) return;
    const list = Array.isArray(scanDevices) ? scanDevices.slice() : [];
    const priorityOf = (dev) => {
      const status = String(dev && dev.status || "").toLowerCase();
      if (status === "unreachable") return 0;
      if (status === "slow") return 1;
      const role = String(dev && dev.device_role || "").toLowerCase();
      if (role === "main router" || (dev && dev.device_type === "router")) return 2;
      return 3;
    };
    list.sort((a, b) => {
      const pDiff = priorityOf(a) - priorityOf(b);
      if (pDiff !== 0) return pDiff;
      const aLat = number(a && (a.avg_latency_ms ?? a.avg_latency ?? a.latency_ms)) ?? -1;
      const bLat = number(b && (b.avg_latency_ms ?? b.avg_latency ?? b.latency_ms)) ?? -1;
      return bLat - aLat;
    });

    const visible = list.slice(0, 6);
    if (meta) {
      meta.textContent = list.length > visible.length ? `Showing ${visible.length} of ${list.length}` : "";
    }
    tbody.replaceChildren();
    if (!visible.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.textContent = "No devices recorded in this scan.";
      row.append(cell);
      tbody.append(row);
      return;
    }

    visible.forEach((dev) => {
      const row = document.createElement("tr");
      const nameCell = document.createElement("td");
      nameCell.className = "report-dev-name";
      const displayName = resolveDeviceName(dev);
      nameCell.textContent = displayName;
      if (dev && dev.ip_address && dev.ip_address !== displayName) {
        nameCell.dataset.tooltip = String(dev.ip_address);
      }

      const avgVal = isReachableDevice(dev)
        ? number(dev && (dev.avg_latency_ms ?? dev.avg_latency ?? dev.latency_ms))
        : null;
      const maxVal = isReachableDevice(dev)
        ? (number(dev && (dev.max_latency_ms ?? dev.max_latency)) ?? avgVal)
        : null;
      const lossVal = number(dev && (dev.packet_loss_pct ?? dev.packet_loss));

      const avgCell = document.createElement("td");
      avgCell.className = "num";
      avgCell.textContent = avgVal === null ? "—" : `${Math.round(avgVal)} ms`;

      const maxCell = document.createElement("td");
      maxCell.className = "num";
      maxCell.textContent = maxVal === null ? "—" : `${Math.round(maxVal)} ms`;

      const lossCell = document.createElement("td");
      lossCell.className = "num";
      lossCell.textContent = lossVal === null ? "—" : `${formatNumber(lossVal)}%`;

      const statusText = String(dev && dev.status || "Healthy");
      const statusTone = statusStyle(statusText).tone;
      const statusCell = document.createElement("td");
      statusCell.className = "status-col";
      const statusWrap = document.createElement("span");
      statusWrap.className = "report-dev-status";
      statusWrap.dataset.tone = statusTone;
      const dot = document.createElement("span");
      dot.className = "report-dev-status-dot";
      dot.setAttribute("aria-hidden", "true");
      statusWrap.append(dot, document.createTextNode(statusText));
      statusCell.append(statusWrap);

      row.append(nameCell, avgCell, maxCell, lossCell, statusCell);
      tbody.append(row);
    });
  }

  function renderReportDocument(report) {
    if (!report || !report.scan) return;
    const scan = report.scan;
    const scanDevices = Array.isArray(scan.devices) ? scan.devices : [];
    const stats = report.stats || {};
    const plan = report.action_plan || {};
    const info = report.network_info || {};
    const comparison = report.comparison || {};
    const isLatest = !latestScan || scanKeyOf(scan) === scanKeyOf(latestScan);
    const stampText = formatDate(scan.timestamp || scan.started_at);
    setText("report-preview-caption", `${isLatest ? "From latest scan" : "From historical scan"} · ${stampText}`);

    const rawScore = number(plan.health && plan.health.score)
      ?? number(scan.health_score)
      ?? (isLatest ? scoreValue() : null);
    const ring = document.getElementById("report-ring-progress");
    const labelNode = document.getElementById("report-health-label");
    const ringCirc = 251.33;
    if (rawScore === null) {
      setText("report-health", "—");
      if (labelNode) {
        labelNode.textContent = "Not scanned";
        labelNode.dataset.tone = "neutral";
      }
      if (ring) {
        ring.style.strokeDashoffset = String(ringCirc);
        ring.style.stroke = "var(--track)";
      }
    } else {
      const clamped = Math.round(clamp(rawScore, 0, 100));
      const band = scoreBand(
        clamped,
        (plan.health && plan.health.label) || scan.health_label || null,
        (plan.health && plan.health.tone) || scan.health_tone || null,
      );
      const reportLabel = String((plan.health && plan.health.label) || band.label);
      const reportTone = String((plan.health && plan.health.tone) || band.tone);
      const ringColor = reportTone === "ok"
        ? "var(--ok-solid)"
        : reportTone === "warn"
          ? "var(--warn-solid)"
          : "var(--bad-solid)";
      setText("report-health", String(clamped));
      if (labelNode) {
        labelNode.textContent = reportLabel;
        labelNode.dataset.tone = reportTone;
      }
      if (ring) {
        ring.style.strokeDashoffset = (ringCirc * (1 - clamped / 100)).toFixed(2);
        ring.style.stroke = ringColor;
      }
    }

    const deviceCount = number(stats.device_count) ?? scanDevices.length;
    const avgLat = stats.average_latency_ms === null ? null : (number(stats.average_latency_ms) ?? scanLatencyAverage(scan));
    const avgLoss = stats.average_packet_loss === null ? null : (number(stats.average_packet_loss) ?? scanLossAverage(scan));
    const riskCount = number(stats.risk_count) ?? countRiskyDevices(scanDevices);
    setText("report-device-count", String(deviceCount));
    setText("report-avg-latency", avgLat === null ? "—" : `${Math.round(avgLat)} ms`);
    setText("report-avg-loss", avgLoss === null ? "—" : `${formatNumber(avgLoss)}%`);
    setText("report-risk-count", String(riskCount));

    const compLine = comparison.has_previous
      ? `Compared to previous scan: ${comparison.summary_text || "No change recorded."}`
      : String(comparison.summary_text || "First recorded baseline scan.");
    setText("report-comparison-line", compLine);

    const topActionsList = document.getElementById("report-top-actions");
    if (topActionsList) {
      topActionsList.replaceChildren();
      const topActions = Array.isArray(plan.top_actions) ? plan.top_actions.slice(0, 3) : [];
      if (topActions.length) {
        topActions.forEach((step) => {
          const item = document.createElement("li");
          item.textContent = scrubUnknownDeviceNames(step, scanDevices);
          topActionsList.append(item);
        });
      } else {
        const clearItem = document.createElement("li");
        clearItem.className = "is-clear";
        clearItem.textContent = "No priority actions needed — your network looks healthy.";
        topActionsList.append(clearItem);
      }
    }

    renderReportDevicesSummary(scanDevices);

    const routerDev = scanDevices.find((d) => d && (d.device_role === "Main Router" || d.device_type === "router"));
    setText("report-local-ip", (info && info.ip_address) || (networkInfo && networkInfo.ip_address) || "Not available");
    setText("report-subnet", scan.subnet || scan.network || info.subnet || (networkInfo && networkInfo.subnet) || "Not available");
    setText("report-gateway-ip", info.gateway_ip || (networkInfo && networkInfo.gateway_ip) || (routerDev && routerDev.ip_address) || "Not available");
    setText("report-last-scan", stampText);
  }

  async function selectReportScan(scanId) {
    selectedReportScanId = scanId;
    renderReportHistoryList();
    const localMatch = scanHistory.find((entry) => scanKeyOf(entry) === String(scanId))
      || (latestScan && scanKeyOf(latestScan) === String(scanId) ? latestScan : null);
    if (localMatch) {
      const localReport = buildLocalReportSnapshot(localMatch);
      selectedReportData = localReport;
      renderReportDocument(localReport);
    }
    const seq = ++reportRequestSeq;
    try {
      const bridge = window.pywebview && window.pywebview.api;
      if (!bridge || typeof bridge.get_scan_report !== "function") return;
      const remote = await bridge.get_scan_report(String(scanId));
      if (seq !== reportRequestSeq) return;
      if (remote && remote.status === "ok" && remote.scan) {
        selectedReportData = remote;
        renderReportDocument(remote);
      }
    } catch (_error) {
      // Keep local snapshot rendered cleanly if bridge call fails.
    }
  }

  function renderReports() {
    const emptyState = document.getElementById("reports-empty-state");
    const workspace = document.getElementById("reports-workspace");
    if (isScanning) {
      if (emptyState) emptyState.hidden = true;
      if (workspace) workspace.hidden = true;
      updateToolbarAvailability();
      return;
    }
    const entries = sortScansNewestFirst(scanHistory.length ? scanHistory : (latestScan ? [latestScan] : []));
    const hasReports = entries.length > 0;
    if (emptyState) emptyState.hidden = hasReports;
    if (workspace) workspace.hidden = !hasReports;
    updateToolbarAvailability();
    if (!hasReports) return;

    if (!selectedReportScanId || !entries.some((entry) => scanKeyOf(entry) === String(selectedReportScanId))) {
      selectedReportScanId = scanKeyOf(entries[0]);
      selectedReportData = null;
    }

    renderReportsSparkline();
    renderReportHistoryList();
    if (selectedReportData && scanKeyOf(selectedReportData.scan) === String(selectedReportScanId)) {
      renderReportDocument(selectedReportData);
    } else {
      const activeScan = entries.find((entry) => scanKeyOf(entry) === String(selectedReportScanId)) || entries[0];
      const fallbackReport = buildLocalReportSnapshot(activeScan);
      renderReportDocument(fallbackReport);
      const activeKey = scanKeyOf(activeScan);
      if (activeKey && window.pywebview && window.pywebview.api && typeof window.pywebview.api.get_scan_report === "function") {
        selectReportScan(activeKey);
      }
    }
    renderGlossary();
  }

  function renderGlossary() {
    const list = document.getElementById("report-glossary-list");
    if (!list || !glossaryItems.length) return;
    list.replaceChildren();
    glossaryItems.forEach((item) => {
      if (!item || !item.term) return;
      const row = document.createElement("div");
      row.className = "glossary-row";
      const term = document.createElement("dt");
      term.textContent = String(item.term);
      const definition = document.createElement("dd");
      definition.textContent = String(item.definition || "");
      row.append(term, definition);
      list.append(row);
    });
  }

  function securitySeverityMeta(severity) {
    const normalized = String(severity || "Info").toLowerCase();
    if (normalized === "high") {
      return { key: "high", label: "High", riskLabel: "High risk", dotClass: "sev-dot-high", rowDotClass: "is-high" };
    }
    if (normalized === "medium") {
      return { key: "medium", label: "Medium", riskLabel: "Medium risk", dotClass: "sev-dot-medium", rowDotClass: "is-medium" };
    }
    return { key: "info", label: "Info", riskLabel: "Info", dotClass: "sev-dot-info", rowDotClass: "is-info" };
  }

  function splitFixSteps(text) {
    const cleaned = String(text || "").trim();
    if (!cleaned) return ["Review this device's settings and re-run a scan to confirm."];
    const parts = cleaned
      .split(/(?<=[.!?])\s+/)
      .map((item) => item.trim())
      .filter(Boolean);
    return parts.length ? parts : [cleaned];
  }

  function buildSecurityFindings() {
    const source = Array.isArray(actionPlan.security_findings) && actionPlan.security_findings.length
      ? actionPlan.security_findings
      : backendSecurityFindings;

    const findings = [];
    const seenKeys = new Set();

    (Array.isArray(source) ? source : []).forEach((item) => {
      if (!item || typeof item !== "object") return;
      const key = String(item.key || "").trim();
      if (!key || seenKeys.has(key)) return;
      seenKeys.add(key);
      const rawSev = String(item.severity || "Info");
      const severity = rawSev.toLowerCase() === "high" ? "High" : rawSev.toLowerCase() === "medium" ? "Medium" : "Info";
      const ip = String(item.ip_address || "").trim();
      const problemText = scrubUnknownDeviceNames(item.problem || item.title || "Network advisory", devices);
      const fixText = scrubUnknownDeviceNames(item.fix_step || "Review device settings and re-run scan.", devices);
      const steps = Array.isArray(item.steps) && item.steps.length
        ? item.steps.map((s) => scrubUnknownDeviceNames(s, devices))
        : splitFixSteps(fixText);
      const isExpected = Boolean(item.expected) || expectedFindings.has(key);
      findings.push({
        key,
        kind: String(item.kind || (item.port ? "port" : "recommendation")),
        ip,
        mac: String(item.mac_address || ""),
        port: number(item.port),
        severity,
        problem: problemText,
        context: String(item.context || (ip ? `${deviceName(ip)} · ${ip}` : "Local network")),
        meaning: scrubUnknownDeviceNames(item.meaning || item.explanation || "Detected during your latest network scan.", devices),
        fixSummary: fixText,
        steps,
        expected: isExpected,
      });
    });

    findings.sort((a, b) => riskRank(a.severity) - riskRank(b.severity));
    return findings;
  }

  function renderSecurityNewDevices(selectedIp = "") {
    const section = document.getElementById("security-new-devices");
    const list = document.getElementById("security-new-devices-list");
    const newPill = document.getElementById("security-new-pill");
    if (!section || !list) return;
    const newDevices = devices.filter((device) => (
      device.is_new && (!selectedIp || String(device.ip_address || "").trim() === selectedIp)
    ));
    section.hidden = newDevices.length === 0;
    if (!newDevices.length) return;
    setText("new-device-heading", `New devices · ${newDevices.length}`);
    const untrustedCount = newDevices.filter((d) => !trustedDevices.has(deviceKey(d))).length;
    if (newPill) {
      newPill.textContent = untrustedCount ? `${untrustedCount} unverified` : "All trusted";
    }
    list.replaceChildren();
    newDevices.forEach((device) => {
      const key = deviceKey(device);
      const isTrusted = trustedDevices.has(key);
      const ip = String(device.ip_address || "");
      const mac = String(device.mac_address || "No MAC recorded");
      const rawVendor = String(device.vendor || "").trim();
      const vendor = !PLACEHOLDER_DEVICE_NAMES.has(rawVendor.toLowerCase()) ? rawVendor : "Unidentified vendor";
      const displayName = resolveDeviceName(device);

      const item = document.createElement("div");
      item.className = "security-new-item";

      const meta = document.createElement("div");
      meta.className = "security-new-meta";
      const title = document.createElement("strong");
      title.textContent = `${displayName} · ${ip}`;
      const sub = document.createElement("span");
      sub.textContent = `${mac} · ${vendor}`;
      meta.append(title, sub);

      const actions = document.createElement("div");
      actions.className = "security-new-actions";

      const nameWrap = document.createElement("label");
      nameWrap.className = "search-field";
      const nameInput = document.createElement("input");
      nameInput.type = "text";
      nameInput.maxLength = 64;
      nameInput.placeholder = "Assign name…";
      nameInput.value = String(device.nickname || "");
      nameInput.setAttribute("aria-label", `Name device ${ip}`);
      nameWrap.append(nameInput);

      const saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.className = "button button-secondary";
      saveBtn.textContent = "Name";
      saveBtn.addEventListener("click", async () => {
        const rawMac = String(device.mac_address || "").trim();
        if (!/^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$/i.test(rawMac)) {
          openAlertDialog({
            title: "Cannot rename device",
            message: "This device has no valid MAC address recorded yet.",
            tone: "warn",
            confirmLabel: "OK",
          });
          return;
        }
        const nextName = nameInput.value.trim();
        saveBtn.disabled = true;
        try {
          const result = await getBridge().rename_device(rawMac, nextName);
          if (!result || result.status !== "saved") throw new Error(result && result.message || "Could not save nickname.");
          const savedLabel = typeof result.nickname === "string" ? result.nickname : nextName;
          trustedDevices.add(key);
          updateState(result, { preserveMeta: true });
          showHudToast(savedLabel ? `Named "${savedLabel}"` : "Device name cleared");
        } catch (err) {
          showHudToast(err.message || "Could not save name", true);
        } finally {
          saveBtn.disabled = false;
        }
      });

      const trustBtn = document.createElement("button");
      trustBtn.type = "button";
      trustBtn.className = "button button-secondary";
      trustBtn.setAttribute("aria-pressed", String(isTrusted));
      trustBtn.textContent = isTrusted ? "Trusted ✓" : "Trust";
      trustBtn.addEventListener("click", () => {
        if (trustedDevices.has(key)) trustedDevices.delete(key);
        else trustedDevices.add(key);
        renderSecurityNewDevices();
        showHudToast(trustedDevices.has(key) ? `${displayName} marked trusted` : `${displayName} unmarked`);
      });

      actions.append(nameWrap, saveBtn, trustBtn);
      item.append(meta, actions);
      list.append(item);
    });
  }

  function renderSecuritySummaryStrip(activeFindings, selectedIp = "") {
    const highCount = activeFindings.filter((f) => f.severity === "High").length;
    const medCount = activeFindings.filter((f) => f.severity === "Medium").length;
    const infoCount = activeFindings.filter((f) => f.severity === "Info").length;
    setText("security-all-count", String(activeFindings.length));
    setText("high-risk-count", String(highCount));
    setText("medium-risk-count", String(medCount));
    setText("info-risk-count", String(infoCount));
    const idleLabel = selectedIp
      ? `Filtered: ${deviceName(selectedIp)} (${selectedIp})`
      : `${devices.length} ${pluralize(devices.length, "device")} checked`;
    setText(
      "security-devices-checked",
      pendingPortScan
        ? `Checking ${pendingPortScan === "__all__" ? "all reachable devices" : pendingPortScan}…`
        : idleLabel,
    );
    document.querySelectorAll("[data-security-filter]").forEach((btn) => {
      const active = (btn.dataset.securityFilter || "all") === securitySeverityFilter;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
  }

  function renderSecurityFindingRows(items, useNeutralDots = false) {
    const list = document.createElement("div");
    list.className = "severity-finding-list";
    items.forEach((finding) => {
      const sevMeta = securitySeverityMeta(finding.severity);
      const row = document.createElement("button");
      row.type = "button";
      row.dataset.findingKey = finding.key;
      row.className = `severity-finding-row${selectedSecurityFindingKey === finding.key ? " is-selected" : ""}${finding.expected ? " is-expected" : ""}`;

      const rowDot = document.createElement("span");
      rowDot.className = `finding-row-dot ${useNeutralDots ? "is-neutral" : sevMeta.rowDotClass}`;
      rowDot.setAttribute("aria-hidden", "true");

      const problem = document.createElement("div");
      problem.className = "severity-finding-problem";
      const title = document.createElement("strong");
      title.textContent = finding.problem;
      const ctx = document.createElement("span");
      ctx.textContent = finding.context;
      problem.append(title, ctx);

      const chevron = document.createElement("span");
      chevron.className = "finding-row-chevron";
      chevron.setAttribute("aria-hidden", "true");
      chevron.innerHTML = icon("chevron-right");

      row.append(rowDot, problem, chevron);
      row.addEventListener("click", () => {
        selectedSecurityFindingKey = finding.key;
        renderSecurity();
      });
      list.append(row);
    });
    return list;
  }

  function renderSecurityFindingGroup(groupKey, label, items, isDisclosure = false) {
    if (isDisclosure) {
      const box = document.createElement("section");
      box.className = "severity-group severity-group-disclosure";
      const isCollapsed = Boolean(securityGroupCollapsed[groupKey]);

      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "severity-group-toggle";
      toggle.setAttribute("aria-expanded", String(!isCollapsed));
      const titleWrap = document.createElement("span");
      titleWrap.className = "severity-group-title";
      const chev = document.createElement("span");
      chev.className = "sev-chevron";
      chev.setAttribute("aria-hidden", "true");
      chev.innerHTML = icon("chevron-right");
      const lbl = document.createElement("span");
      lbl.textContent = `${label} (${items.length})`;
      titleWrap.append(chev, lbl);
      toggle.append(titleWrap);

      const list = renderSecurityFindingRows(items, groupKey === "expected");
      list.hidden = isCollapsed;

      toggle.addEventListener("click", () => {
        const nextCollapsed = !Boolean(securityGroupCollapsed[groupKey]);
        securityGroupCollapsed[groupKey] = nextCollapsed;
        toggle.setAttribute("aria-expanded", String(!nextCollapsed));
        list.hidden = nextCollapsed;
      });

      box.append(toggle, list);
      return box;
    }

    const section = document.createElement("section");
    section.className = "security-section";
    const heading = document.createElement("h4");
    heading.className = "security-section-label";
    heading.textContent = `${label} · ${items.length}`;

    const card = document.createElement("div");
    card.className = "severity-group";
    card.append(renderSecurityFindingRows(items, false));

    section.append(heading, card);
    return section;
  }

  function renderSecurityDetailPanel(allFindings) {
    const emptyBox = document.getElementById("security-detail-empty");
    const contentBox = document.getElementById("security-detail-content");
    if (!emptyBox || !contentBox) return;

    const finding = allFindings.find((item) => item.key === selectedSecurityFindingKey) || null;
    if (!finding) {
      selectedSecurityFindingKey = "";
      emptyBox.hidden = false;
      contentBox.hidden = true;
      return;
    }

    emptyBox.hidden = true;
    contentBox.hidden = false;

    const sevMeta = securitySeverityMeta(finding.severity);
    const sevBadge = document.getElementById("security-detail-severity");
    if (sevBadge) {
      sevBadge.replaceChildren();
      const dot = document.createElement("span");
      dot.className = `sev-dot ${sevMeta.dotClass}`;
      dot.setAttribute("aria-hidden", "true");
      sevBadge.append(dot, document.createTextNode(`${sevMeta.riskLabel}${finding.expected ? " · Expected" : ""}`));
    }
    setText("security-detail-title", finding.problem);
    setText("security-detail-meta", finding.port ? `${finding.context} · Port ${finding.port}` : finding.context);
    setText("security-detail-meaning", finding.meaning);

    const stepsList = document.getElementById("security-detail-steps");
    if (stepsList) {
      stepsList.replaceChildren();
      finding.steps.forEach((step) => {
        const li = document.createElement("li");
        li.textContent = step;
        stepsList.append(li);
      });
    }

    const expectedBtn = document.getElementById("security-detail-expected-btn");
    if (expectedBtn) {
      expectedBtn.textContent = finding.expected ? "Restore finding" : "Mark as expected";
      expectedBtn.disabled = false;
    }
    const recheckBtn = document.getElementById("security-detail-recheck-btn");
    if (recheckBtn) {
      recheckBtn.hidden = finding.kind !== "port";
      recheckBtn.disabled = false;
      recheckBtn.textContent = "Re-check port";
    }
    const feedback = document.getElementById("security-detail-feedback");
    if (feedback) {
      feedback.hidden = true;
      feedback.textContent = "";
    }
  }

  function renderSecurity() {
    const emptyState = document.getElementById("security-empty-state");
    const workspace = document.getElementById("security-workspace");
    const groupsContainer = document.getElementById("security-severity-groups");
    updateToolbarAvailability();
    if (isScanning) {
      if (emptyState) emptyState.hidden = true;
      if (workspace) workspace.hidden = true;
      return;
    }

    if (!latestScan) {
      if (emptyState) emptyState.hidden = false;
      if (workspace) workspace.hidden = true;
      return;
    }
    if (emptyState) emptyState.hidden = true;
    if (workspace) workspace.hidden = false;
    if (!groupsContainer) return;

    const selectedIp = String(document.getElementById("security-device")?.value || "").trim();
    const allFindings = buildSecurityFindings();
    const visibleFindings = selectedIp
      ? allFindings.filter((item) => String(item.ip || "").trim() === selectedIp)
      : allFindings;
    const activeFindings = visibleFindings.filter((item) => !item.expected);
    const expectedList = visibleFindings.filter((item) => item.expected);

    renderSecuritySummaryStrip(activeFindings, selectedIp);
    renderSecurityNewDevices(selectedIp);

    if (selectedSecurityFindingKey && !visibleFindings.some((item) => item.key === selectedSecurityFindingKey)) {
      selectedSecurityFindingKey = "";
    }
    if (!selectedSecurityFindingKey && activeFindings.length) {
      selectedSecurityFindingKey = activeFindings[0].key;
    }

    groupsContainer.replaceChildren();
    const highItems = activeFindings.filter((f) => f.severity === "High");
    const mediumItems = activeFindings.filter((f) => f.severity === "Medium");
    const infoItems = activeFindings.filter((f) => f.severity === "Info");

    const groups = [
      { key: "high", label: "High", items: highItems },
      { key: "medium", label: "Medium", items: mediumItems },
      { key: "info", label: "Info", items: infoItems },
    ].filter((group) => (
      group.items.length > 0
      && (securitySeverityFilter === "all" || securitySeverityFilter === group.key)
    ));

    if (!groups.length && !expectedList.length) {
      const clearBox = document.createElement("div");
      clearBox.className = "insight-row insight-ok";
      clearBox.innerHTML = `<span class="insight-symbol" aria-hidden="true">${icon("check-circle")}</span><span>No matching findings. Use Rescan ports in the top toolbar to run a fresh port check.</span>`;
      groupsContainer.append(clearBox);
    } else {
      groups.forEach((group) => {
        groupsContainer.append(
          renderSecurityFindingGroup(group.key, group.label, group.items, false),
        );
      });
      if (expectedList.length && securitySeverityFilter === "all") {
        groupsContainer.append(
          renderSecurityFindingGroup("expected", "Expected", expectedList, true),
        );
      }
    }

    renderSecurityDetailPanel(visibleFindings);
  }

  async function toggleSelectedFindingExpected() {
    const allFindings = buildSecurityFindings();
    const finding = allFindings.find((item) => item.key === selectedSecurityFindingKey);
    if (!finding) return;
    const btn = document.getElementById("security-detail-expected-btn");
    const nextExpected = !finding.expected;
    if (btn) btn.disabled = true;
    try {
      const result = await getBridge().mark_finding_expected(finding.key, nextExpected);
      if (!result || result.status !== "ok") {
        throw new Error(result && result.message || "Could not update finding status.");
      }
      if (result.state && typeof result.state === "object") {
        updateState(result.state, { preserveMeta: true });
      } else {
        expectedFindings.clear();
        if (Array.isArray(result.expected_findings)) {
          result.expected_findings.forEach((key) => expectedFindings.add(String(key)));
        } else if (nextExpected) {
          expectedFindings.add(finding.key);
        }
        renderSecurity();
      }
      showHudToast(nextExpected ? "Marked finding as expected" : "Restored finding to active list");
    } catch (error) {
      if (btn) btn.disabled = false;
      showHudToast(error.message || "Could not save status", true);
    }
  }

  async function recheckSelectedFindingPort() {
    const allFindings = buildSecurityFindings();
    const finding = allFindings.find((item) => item.key === selectedSecurityFindingKey);
    if (!finding || finding.kind !== "port" || !finding.ip || !finding.port) return;
    const btn = document.getElementById("security-detail-recheck-btn");
    const feedback = document.getElementById("security-detail-feedback");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Checking…";
    }
    try {
      const result = await getBridge().recheck_device_port(finding.ip, finding.port);
      if (!result || result.status !== "ok") {
        throw new Error(result && result.message || "Port re-check failed.");
      }
      if (securityResults.has(finding.ip)) {
        securityResults.set(
          finding.ip,
          Array.isArray(result.open_ports)
            ? normalizePorts(result.open_ports)
            : normalizePorts(securityResults.get(finding.ip)).filter((p) => result.is_open || p !== finding.port),
        );
      }
      if (result.state && typeof result.state === "object") {
        updateState(result.state, { preserveMeta: true });
      }
      if (!result.is_open) {
        if (!result.state) renderSecurity();
        const activeInspected = inspectedDevice();
        if (activeInspected) renderDeviceInspector(activeInspected);
        showHudToast(`Port ${finding.port} on ${finding.ip} is now closed`);
      } else {
        if (feedback) {
          feedback.textContent = `Port ${finding.port} is still responding on ${finding.ip}.`;
          feedback.hidden = false;
        }
        showHudToast(`Port ${finding.port} is still open`);
      }
    } catch (error) {
      showHudToast(error.message || "Port re-check failed", true);
    } finally {
      if (btn && btn.isConnected) {
        btn.disabled = false;
        btn.textContent = "Re-check port";
      }
    }
  }

  function normalizePorts(ports) {
    if (!Array.isArray(ports)) return [];
    return [...new Set(ports.map(number).filter((port) => port !== null).map(Math.round))];
  }

  function riskRank(risk) {
    return risk === "High" ? 0 : risk === "Medium" ? 1 : 2;
  }

  function deviceName(ip) {
    const device = devices.find((item) => item.ip_address === ip);
    return device ? resolveDeviceName(device) : ip;
  }

  async function rescanSecurityPorts(deviceIp = "") {
    if (!latestScan) {
      showHudToast("Run a network scan first", true);
      return;
    }
    const cleanedIp = String(deviceIp || "").trim();
    const btn = document.getElementById("security-check-button");
    const labelSpan = btn ? btn.querySelector("span") : null;
    const prevLabel = labelSpan ? labelSpan.textContent : "Rescan ports";
    pendingPortScan = cleanedIp || "__all__";
    if (btn) btn.disabled = true;
    if (labelSpan) labelSpan.textContent = "Rescanning…";
    setText(
      "security-devices-checked",
      cleanedIp ? `Checking ${cleanedIp}…` : "Checking all reachable devices…",
    );
    try {
      const result = await getBridge().rescan_all_ports(cleanedIp || null);
      if (!result || result.status !== "ok") {
        throw new Error(result && result.message || "The port rescan could not finish.");
      }
      pendingPortScan = null;
      if (result.scanned_ports && typeof result.scanned_ports === "object") {
        Object.entries(result.scanned_ports).forEach(([ip, ports]) => {
          securityResults.set(ip, normalizePorts(ports));
        });
      }
      updateState(result, { preserveMeta: true });
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
      const count = number(result.scanned_count) || 0;
      showHudToast(
        cleanedIp
          ? `Ports updated for ${deviceName(cleanedIp)}`
          : `Ports checked across ${count} active ${pluralize(count, "device")}`,
      );
    } catch (error) {
      pendingPortScan = null;
      renderSecurity();
      showActionStatus(error.message || "Port rescan failed", "bad");
    } finally {
      if (btn && btn.isConnected) {
        btn.disabled = !Boolean(latestScan);
        if (labelSpan) labelSpan.textContent = prevLabel || (sharedCopy.buttons && sharedCopy.buttons.rescan_ports) || "Rescan ports";
      }
    }
  }

  async function startPortScan(ip) {
    if (!ip) {
      showHudToast("Choose a device to check", true);
      document.getElementById("security-device")?.focus();
      return;
    }
    pendingPortScan = ip;
    setText("security-devices-checked", `Checking ${ip}…`);
    try {
      const result = await getBridge().scan_device_ports(ip);
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The port check could not start.");
      }
    } catch (error) {
      pendingPortScan = null;
      inspectorPendingPortIp = "";
      setText("security-devices-checked", `${devices.length} ${pluralize(devices.length, "device")} checked`);
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
      showActionStatus(error.message, "bad");
    }
  }

  async function startScan() {
    try {
      const result = await getBridge().start_scan();
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The network scan could not start.");
      }
      setScanRunning(true);
    } catch (error) {
      setConnectionStatus("Scan could not start", "bad");
      openAlertDialog({
        title: "Cannot scan local network",
        message: error.message || "No active private network adapter was detected.",
        tone: "bad",
        confirmLabel: "OK",
      });
    }
  }

  async function cancelScan() {
    const confirmed = await openAlertDialog({
      title: "Stop network scan?",
      message: "Hosts already discovered will remain in the table, and remaining addresses will be skipped.",
      tone: "warn",
      confirmLabel: "Stop scan",
      cancelLabel: "Keep scanning",
    });
    if (!confirmed) return;
    try {
      const result = await getBridge().cancel_scan();
      if (result && result.status === "cancelling") setText("scan-progress-label", "Stopping scan…");
      if (result && result.status === "not_running") setScanRunning(false);
      if (result && result.status === "closed") throw new Error("The local BLIP window is closing.");
    } catch (error) {
      openAlertDialog({
        title: "Could not stop scan",
        message: error.message || "Unable to communicate with the local scanner.",
        tone: "bad",
        confirmLabel: "OK",
      });
    }
  }

  function setScanRunning(running) {
    isScanning = Boolean(running);
    document.body.classList.toggle("is-scanning", isScanning);
    const statusbarIdle = document.getElementById("statusbar-idle");
    if (statusbarIdle) statusbarIdle.hidden = isScanning;
    document.getElementById("scan-progress").hidden = !isScanning;
    document.getElementById("cancel-scan-button").hidden = !isScanning;
    document.getElementById("scan-button").disabled = isScanning;
    document.querySelectorAll("[data-skeleton]").forEach((element) => { element.hidden = !isScanning; });
    if (isScanning) {
      ["reports-empty-state", "reports-workspace", "security-empty-state", "security-workspace"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.hidden = true;
      });
      setConnectionStatus("Scanning local network", "info");
      setText("scan-progress-label", "Getting ready…");
      document.getElementById("scan-progress-track").setAttribute("aria-valuenow", "0");
      document.getElementById("scan-progress-value").style.width = "0%";
    } else {
      renderReports();
      renderSecurity();
    }
  }

  function handleScanProgress(progress) {
    const total = number(progress.total) || 0;
    const completed = number(progress.completed) || 0;
    const percent = total ? clamp(completed / total * 100, 0, 100) : 0;
    document.getElementById("scan-progress-track").setAttribute("aria-valuenow", String(Math.round(percent)));
    document.getElementById("scan-progress-value").style.width = `${percent}%`;
    const label = progress.message
      ? String(progress.message)
      : `${completed} / ${total} hosts · ${number(progress.active) || 0} responding`;
    setText("scan-progress-label", label);
  }

  function handleScanComplete(payload) {
    setScanRunning(false);
    if (payload && payload.latest_scan) {
      securityResults.clear();
      const completedId = payload.scan_id ? String(payload.scan_id) : (scanKeyOf(payload.latest_scan) || null);
      selectedReportScanId = completedId;
      selectedReportData = null;
      updateState(payload, { preserveMeta: true, selectLatestReport: true });
    }
    const cancelled = Boolean(payload.cancelled);
    setConnectionStatus(cancelled ? "Scan stopped" : "Scan complete", cancelled ? "warn" : "ok");
    const foundCount = `${devices.length} ${pluralize(devices.length, "device")} found`;
    setText("scan-progress-label", cancelled ? `Scan stopped · ${foundCount}` : foundCount);
  }

  async function runTroubleshoot(scrollToCheckCard = false) {
    const scoreBtn = document.getElementById("score-troubleshoot-button");
    const dashBtn = document.getElementById("dashboard-check-button");
    if (scrollToCheckCard) {
      const card = document.querySelector(".dashboard-check-card");
      if (card && typeof card.scrollIntoView === "function") {
        card.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }
    if (scoreBtn) scoreBtn.disabled = true;
    if (dashBtn) dashBtn.disabled = true;
    setResultPanel("Checking your PC adapter, router, and internet connection…", []);
    try {
      document.querySelectorAll(".troubleshoot-step").forEach((step) => {
        step.classList.remove("is-complete", "is-failed", "is-limited");
        setPill(step.querySelector(".status-pill"), "Checking", "info");
        const latNode = step.querySelector("[data-hop-latency]");
        if (latNode) latNode.textContent = "— ms";
      });
      const result = await getBridge().run_troubleshoot();
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The connection check could not start.");
      }
    } catch (error) {
      if (scoreBtn) scoreBtn.disabled = false;
      if (dashBtn) dashBtn.disabled = false;
      setResultPanel(error.message, []);
    }
  }

  function handleTroubleshoot(result) {
    const hops = result.hops || {};
    const states = {
      adapter: {
        label: hops.adapter && hops.adapter.connected ? "Ready" : "Not ready",
        latency: null,
      },
      gateway: {
        label: hops.gateway && hops.gateway.reachable ? "Ready" : "Not ready",
        latency: number(hops.gateway && hops.gateway.avg_latency_ms),
      },
      internet: {
        label: hops.internet && hops.internet.reachable
          ? hops.dns && !hops.dns.resolved ? "Limited" : "Ready"
          : "Not ready",
        latency: number(hops.internet && hops.internet.avg_latency_ms),
      },
    };
    Object.keys(states).forEach((name) => {
      const state = states[name];
      const style = statusStyle(state.label);
      document.querySelectorAll(`.troubleshoot-step[data-hop="${name}"]`).forEach((step) => {
        setPill(step.querySelector(".status-pill"), state.label, style.tone);
        const latNode = step.querySelector("[data-hop-latency]");
        if (latNode) {
          latNode.textContent = state.latency === null ? "— ms" : `${formatNumber(state.latency)} ms`;
        }
        step.classList.toggle("is-complete", state.label === "Ready");
        step.classList.toggle("is-failed", state.label === "Not ready");
        step.classList.toggle("is-limited", state.label === "Limited");
      });
    });
    setResultPanel(result.explanation || "Connection check complete.", result.recommended_actions || [], result.verdict_title);
    if (result.state && typeof result.state === "object") {
      updateState(result.state, { preserveMeta: true });
    }
    const scoreBtn = document.getElementById("score-troubleshoot-button");
    const dashBtn = document.getElementById("dashboard-check-button");
    if (scoreBtn) scoreBtn.disabled = false;
    if (dashBtn) dashBtn.disabled = false;
  }

  function setResultPanel(message, actions, title) {
    const panel = document.getElementById("dashboard-troubleshoot-result");
    if (!panel) return;
    panel.replaceChildren();
    if (title) {
      const heading = document.createElement("strong");
      heading.textContent = title;
      panel.append(heading);
    }
    const description = document.createElement("p");
    description.textContent = message;
    panel.append(description);
    if (Array.isArray(actions) && actions.length) {
      const list = document.createElement("ul");
      list.className = "guidance-list";
      actions.forEach((action) => {
        const item = document.createElement("li");
        item.textContent = String(action);
        list.append(item);
      });
      panel.append(list);
    }
  }

  function selectedLiveHostLabel() {
    const select = document.getElementById("live-watch-target");
    if (!select || !select.value) return "";
    const option = select.options[select.selectedIndex];
    return option ? option.textContent : select.value;
  }

  function updateLiveWatchAlert(tick) {
    const alert = document.getElementById("live-watch-alert");
    if (!alert) return;
    if (!tick || liveAlertDismissed) {
      alert.hidden = true;
      return;
    }
    const avg = number(tick.average_latency_ms ?? tick.avg_ms);
    const sample = number(tick.sample);
    const loss = number(tick.packet_loss_pct ?? tick.loss_pct) || 0;
    const sampleTimedOut = tick.sample === null && liveHistory.length > 0;
    const highLoss = loss >= 5 || sampleTimedOut;
    const highLatency = (avg !== null && avg >= 100) || (sample !== null && sample >= 100);
    if (!highLoss && !highLatency) {
      alert.hidden = true;
      return;
    }
    alert.className = `alert-banner live-watch-alert ${highLoss ? "alert-bad" : ""}`.trim();
    alert.hidden = false;
    const iconBox = alert.querySelector(".alert-icon");
    if (iconBox) iconBox.innerHTML = icon(highLoss ? "x-circle" : "alert-triangle");
    if (highLoss) {
      setText("live-watch-alert-title", sampleTimedOut ? "Ping request timed out" : "Packet loss detected on live watch");
      setText(
        "live-watch-alert-message",
        `${tick.target || "Selected host"} dropped ${formatNumber(loss)}% of recent checks.`,
      );
    } else {
      setText("live-watch-alert-title", "Elevated response latency");
      setText(
        "live-watch-alert-message",
        `Recent responses from ${tick.target || "selected host"} reached ${formatNumber(sample ?? avg)} ms (over 100 ms threshold).`,
      );
    }
  }

  async function startLiveWatch() {
    const target = document.getElementById("live-watch-target").value;
    if (!target) {
      openAlertDialog({
        title: "Choose a host to monitor",
        message: "Select a discovered device or your Main Router before starting Live Watch.",
        tone: "warn",
        confirmLabel: "OK",
      });
      return;
    }
    liveAlertDismissed = false;
    updateLiveWatchAlert(null);
    liveHistory = [];
    setText("live-average", "—");
    setText("live-maximum", "—");
    setText("live-minimum", "—");
    setText("live-loss", "—");
    renderLiveChart();
    try {
      const result = await getBridge().start_live_watch(target, liveWatchInterval);
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "Live Watch could not start.");
      }
      setLiveWatchState(true, result.target || target);
    } catch (error) {
      setPill(document.getElementById("live-watch-state"), "Not running", "bad");
      openAlertDialog({
        title: "Could not start Live Watch",
        message: error.message || "Unable to ping the selected local host.",
        tone: "bad",
        confirmLabel: "OK",
      });
    }
  }

  async function stopLiveWatch() {
    try {
      const result = await getBridge().stop_live_watch();
      if (result && result.status === "error") throw new Error(result.message || "Live Watch could not stop.");
      setLiveWatchState(false);
    } catch (error) {
      openAlertDialog({
        title: "Could not stop Live Watch",
        message: error.message || "Live Watch did not stop cleanly.",
        tone: "bad",
        confirmLabel: "OK",
      });
    }
  }

  async function pingOnce() {
    const target = document.getElementById("live-watch-target").value;
    if (!target) {
      openAlertDialog({
        title: "Choose a host to ping",
        message: "Select a discovered device or your Main Router before running Ping once.",
        tone: "warn",
        confirmLabel: "OK",
      });
      return;
    }
    const button = document.getElementById("ping-once-button");
    const previousLabel = button.textContent;
    button.disabled = true;
    button.textContent = "Pinging…";
    try {
      const result = await getBridge().ping_single_device(target);
      if (!result || result.status !== "ok") {
        throw new Error(result && result.message || "Ping check failed.");
      }
      const entry = {
        host: deviceName(result.ip_address || target),
        ip: result.ip_address || target,
        avg: number(result.avg_latency_ms),
        max: number(result.max_latency_ms),
        loss: number(result.packet_loss_pct) ?? 0,
        status: String(result.host_status || "Healthy"),
        timestamp: result.timestamp || new Date().toISOString(),
      };
      pingOnceResults = [entry, ...pingOnceResults].slice(0, 12);
      renderPingOnceTable();
    } catch (error) {
      openAlertDialog({
        title: "Ping test failed",
        message: error.message || "The host could not be reached.",
        tone: "bad",
        confirmLabel: "OK",
      });
    } finally {
      button.disabled = false;
      button.textContent = previousLabel || "Ping once";
    }
  }

  function renderPingOnceTable() {
    const section = document.getElementById("ping-once-section");
    const tbody = document.getElementById("ping-once-rows");
    if (!section || !tbody) return;
    section.hidden = pingOnceResults.length === 0;
    tbody.replaceChildren();
    pingOnceResults.forEach((entry) => {
      const row = document.createElement("tr");
      const hostCell = document.createElement("td");
      hostCell.textContent = entry.host;
      const ipCell = document.createElement("td");
      ipCell.textContent = entry.ip;
      const avgCell = document.createElement("td");
      avgCell.textContent = formatMs(entry.avg);
      const maxCell = document.createElement("td");
      maxCell.textContent = formatMs(entry.max);
      const lossCell = document.createElement("td");
      lossCell.textContent = `${formatNumber(entry.loss)}%`;
      const statusCell = document.createElement("td");
      const pill = document.createElement("span");
      setPill(pill, entry.status, statusStyle(entry.status).tone);
      statusCell.append(pill);
      const timeCell = document.createElement("td");
      timeCell.textContent = formatShortTime(entry.timestamp);
      row.append(hostCell, ipCell, avgCell, maxCell, lossCell, statusCell, timeCell);
      tbody.append(row);
    });
  }

  function formatShortTime(isoString) {
    if (!isoString) return "";
    const parsed = new Date(isoString);
    if (Number.isNaN(parsed.getTime())) return String(isoString);
    return new Intl.DateTimeFormat(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    }).format(parsed);
  }

  function setLiveWatchState(running, target) {
    liveWatchRunning = running;
    document.getElementById("live-watch-start").hidden = running;
    document.getElementById("live-watch-stop").hidden = !running;
    document.getElementById("live-watch-target").disabled = running;
    setPill(
      document.getElementById("live-watch-state"),
      running ? `Watching ${target} (${liveWatchInterval}s)` : "Not running",
      running ? "ok" : "neutral",
    );
  }

  function renderLiveTick(tick) {
    const rawSamples = Array.isArray(tick.samples) ? tick.samples : [tick.sample];
    const slicedSamples = rawSamples.slice(-90);
    const rawTimes = Array.isArray(tick.timestamps) ? tick.timestamps : [];
    const slicedTimes = rawTimes.slice(-slicedSamples.length);
    const nowIso = new Date().toISOString();
    liveHistory = slicedSamples.map((val, idx) => ({
      latency_ms: number(val),
      timestamp: slicedTimes[idx] || nowIso,
    }));
    const valid = liveHistory.map((item) => item.latency_ms).filter((val) => val !== null);
    const avgVal = number(tick.average_latency_ms ?? tick.avg_ms);
    const maxVal = number(tick.max_latency_ms ?? tick.max_ms);
    const minVal = number(tick.min_latency_ms ?? tick.min_ms) ?? (valid.length ? Math.min(...valid) : null);
    const lossVal = number(tick.packet_loss_pct ?? tick.loss_pct);

    setText("live-average", avgVal === null ? "—" : String(Math.round(avgVal)));
    setText("live-maximum", maxVal === null ? "—" : String(Math.round(maxVal)));
    setText("live-minimum", minVal === null ? "—" : String(Math.round(minVal)));
    setText("live-loss", formatNumber(lossVal));

    if (liveWatchRunning) {
      const intervalLabel = tick.interval_sec ? `${Math.round(Number(tick.interval_sec))}s` : `${liveWatchInterval}s`;
      setPill(document.getElementById("live-watch-state"), `Watching ${tick.target || "local device"} (${intervalLabel})`, "ok");
    }
    updateLiveWatchAlert(tick);
    renderLiveChart();
  }

  function livePointColor(value) {
    if (value === null || value === undefined) return "var(--bad-solid)";
    if (value >= 100) return "var(--warn-solid)";
    return "var(--ok-solid)";
  }

  function renderLiveChart() {
    const target = document.getElementById("live-chart");
    if (!target) return;
    const rawWidth = target.clientWidth;
    const rawHeight = target.clientHeight;
    if (rawWidth <= 0 || rawHeight <= 0) return;
    const width = Math.max(260, Math.floor(rawWidth));
    const height = Math.max(180, Math.floor(rawHeight));
    lastLiveChartWidth = rawWidth;
    lastLiveChartHeight = rawHeight;
    const left = 52;
    const right = width - 16;
    const top = 16;
    const bottom = height - 26;
    const plotWidth = Math.max(60, right - left);
    const capacity = clamp(Math.floor(plotWidth / 14), 12, 90);

    const visibleEntries = liveHistory.slice(-capacity);
    const values = visibleEntries.map((item) => item.latency_ms);
    const validValues = values.filter((value) => value !== null);
    const highest = Math.max(100, ...validValues);
    const tickSize = highest <= 200 ? 50 : Math.ceil(highest / 4 / 50) * 50;
    const axisMax = Math.max(150, Math.ceil(highest / tickSize) * tickSize);

    const xAt = (index) => visibleEntries.length <= 1
      ? left + plotWidth / 2
      : left + (index * plotWidth) / (visibleEntries.length - 1);
    const yAt = (value) => bottom - clamp(value / axisMax, 0, 1) * (bottom - top);

    const ticks = [];
    for (let value = 0; value <= axisMax; value += tickSize) ticks.push(value);
    const grid = ticks.map((value) => {
      const y = yAt(value);
      return `<line x1="${left}" y1="${y.toFixed(1)}" x2="${right}" y2="${y.toFixed(1)}" stroke="var(--hairline)" stroke-width="1"></line><text x="${left - 8}" y="${y.toFixed(1)}" fill="var(--text-tertiary)" font-size="11" text-anchor="end" dominant-baseline="middle">${value} ms</text>`;
    }).join("");

    const thresholdY = yAt(100);
    const thresholdLine = `<line x1="${left}" y1="${thresholdY.toFixed(1)}" x2="${right}" y2="${thresholdY.toFixed(1)}" stroke="var(--warn-solid)" stroke-opacity="0.75" stroke-width="1.25" stroke-dasharray="5 4"></line><text x="${right}" y="${Math.max(top + 10, thresholdY - 6).toFixed(1)}" fill="var(--warn-fg)" font-size="10" font-weight="600" text-anchor="end">100 ms threshold</text>`;

    const points = visibleEntries.map((entry, index) => ({
      index,
      x: xAt(index),
      y: entry.latency_ms === null ? bottom : yAt(entry.latency_ms),
      value: entry.latency_ms,
      timestamp: entry.timestamp,
      color: livePointColor(entry.latency_ms),
    }));

    const lineSegments = [];
    for (let i = 1; i < points.length; i += 1) {
      const prev = points[i - 1];
      const curr = points[i];
      if (prev.value !== null && curr.value !== null) {
        const segColor = prev.value >= 100 || curr.value >= 100 ? "var(--warn-solid)" : "var(--ok-solid)";
        lineSegments.push(
          `<line x1="${prev.x.toFixed(1)}" y1="${prev.y.toFixed(1)}" x2="${curr.x.toFixed(1)}" y2="${curr.y.toFixed(1)}" stroke="${segColor}" stroke-width="2" stroke-linecap="round"></line>`,
        );
      }
    }

    const pointMarkers = points.map((pt) => {
      if (pt.value === null) {
        return `<path d="M ${(pt.x - 4).toFixed(1)} ${(bottom - 4).toFixed(1)} L ${(pt.x + 4).toFixed(1)} ${(bottom + 4).toFixed(1)} M ${(pt.x + 4).toFixed(1)} ${(bottom - 4).toFixed(1)} L ${(pt.x - 4).toFixed(1)} ${(bottom + 4).toFixed(1)}" stroke="var(--bad-solid)" stroke-width="2" stroke-linecap="round"></path>`;
      }
      return `<circle cx="${pt.x.toFixed(1)}" cy="${pt.y.toFixed(1)}" r="3" fill="${pt.color}" stroke="var(--card-inset)" stroke-width="1"></circle>`;
    }).join("");

    const validPoints = points.filter((pt) => pt.value !== null);
    const newest = validPoints.length ? validPoints[validPoints.length - 1] : null;
    const newestHalo = newest
      ? `<circle cx="${newest.x.toFixed(1)}" cy="${newest.y.toFixed(1)}" r="5" fill="${newest.color}" fill-opacity="0.22"></circle>`
      : "";

    const startLabel = visibleEntries.length ? formatShortTime(visibleEntries[0].timestamp) || "Older" : "Older";
    const endLabel = visibleEntries.length ? formatShortTime(visibleEntries[visibleEntries.length - 1].timestamp) || "Latest" : "Latest";

    const hostLabel = selectedLiveHostLabel();
    const emptyText = hostLabel
      ? `Ready to monitor ${hostLabel} — press Start or Ping once`
      : "Select a device above to start monitoring";
    const emptyHint = visibleEntries.length
      ? ""
      : `<div class="live-chart-empty-hint"><span>${escapeHtml(emptyText)}</span></div>`;

    target.innerHTML = `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="live-chart-title"><title id="live-chart-title">Recent Live Watch response times</title>${grid}${thresholdLine}${lineSegments.join("")}${newestHalo}${pointMarkers}<line class="live-chart-crosshair" x1="0" y1="${top}" x2="0" y2="${bottom}" stroke="var(--text-tertiary)" stroke-width="1" stroke-dasharray="3 3" visibility="hidden"></line><circle class="live-chart-focus-dot" cx="0" cy="0" r="4.5" fill="var(--primary)" stroke="var(--card)" stroke-width="2" visibility="hidden"></circle><text x="${left}" y="${height - 8}" fill="var(--text-tertiary)" font-size="11">${escapeHtml(startLabel)}</text><text x="${right}" y="${height - 8}" fill="var(--text-tertiary)" font-size="11" text-anchor="end">${escapeHtml(endLabel)}</text></svg>${emptyHint}<div class="live-chart-readout" hidden></div>`;

    target.setAttribute(
      "aria-label",
      visibleEntries.length
        ? `Rolling chart of ${visibleEntries.length} recent response-time samples`
        : emptyText,
    );

    const svg = target.querySelector("svg");
    const crosshair = target.querySelector(".live-chart-crosshair");
    const focusDot = target.querySelector(".live-chart-focus-dot");
    const readout = target.querySelector(".live-chart-readout");
    if (svg && points.length) {
      svg.addEventListener("mousemove", (event) => {
        const svgRect = svg.getBoundingClientRect();
        const relX = event.clientX - svgRect.left;
        let nearest = points[0];
        let bestDist = Math.abs(relX - nearest.x);
        for (let i = 1; i < points.length; i += 1) {
          const dist = Math.abs(relX - points[i].x);
          if (dist < bestDist) {
            bestDist = dist;
            nearest = points[i];
          }
        }
        crosshair.setAttribute("x1", nearest.x.toFixed(1));
        crosshair.setAttribute("x2", nearest.x.toFixed(1));
        crosshair.setAttribute("visibility", "visible");
        focusDot.setAttribute("cx", nearest.x.toFixed(1));
        focusDot.setAttribute("cy", nearest.y.toFixed(1));
        focusDot.setAttribute("fill", nearest.color);
        focusDot.setAttribute("visibility", "visible");

        const timeLabel = formatShortTime(nearest.timestamp) || "Sample";
        const valLabel = nearest.value === null ? "Timed out" : `${formatNumber(nearest.value)} ms`;
        readout.textContent = `${valLabel} · ${timeLabel}`;
        readout.hidden = false;
        const tipWidth = readout.offsetWidth || 110;
        const tipLeft = clamp(nearest.x - tipWidth / 2, 8, Math.max(8, width - tipWidth - 8));
        const tipTop = clamp(nearest.y - 32, 6, Math.max(6, bottom - 28));
        readout.style.transform = `translate(${Math.round(tipLeft)}px, ${Math.round(tipTop)}px)`;
      });
      svg.addEventListener("mouseleave", () => {
        crosshair.setAttribute("visibility", "hidden");
        focusDot.setAttribute("visibility", "hidden");
        readout.hidden = true;
      });
    }
  }

  function showHudToast(message, isError = false) {
    const toast = document.getElementById("hud-toast");
    const msgNode = document.getElementById("hud-toast-message");
    if (!toast || !msgNode) return;
    if (hudToastTimer) clearTimeout(hudToastTimer);
    msgNode.textContent = String(message || "");
    toast.classList.toggle("is-error", Boolean(isError));
    const iconBox = toast.querySelector(".hud-toast-icon");
    if (iconBox) iconBox.innerHTML = icon(isError ? "x-circle" : "check-circle");
    toast.hidden = false;
    hudToastTimer = setTimeout(() => {
      toast.hidden = true;
      hudToastTimer = null;
    }, 2400);
  }

  async function exportReport(format, useSelectedReport = false) {
    const status = document.getElementById("export-status");
    const targetScanId = useSelectedReport && selectedReportScanId ? String(selectedReportScanId) : undefined;
    if (status) status.textContent = `Preparing ${format.toUpperCase()} report…`;
    try {
      const method = format === "pdf" ? "export_pdf" : "export_html";
      const result = targetScanId !== undefined
        ? await getBridge()[method](targetScanId)
        : await getBridge()[method]();
      if (result.status === "saved") {
        if (status) status.textContent = `${format.toUpperCase()} report saved to ${result.path}`;
        showHudToast(`${format.toUpperCase()} report saved`);
      } else if (result.status === "cancelled") {
        if (status) status.textContent = "Report export cancelled.";
        showHudToast("Export cancelled");
      } else {
        throw new Error(result.message || "The report could not be saved.");
      }
    } catch (error) {
      if (status) status.textContent = error.message || "The report could not be saved.";
      showHudToast(error.message || "Report export failed", true);
    }
  }

  async function copySupportSummary(useSelectedReport = true) {
    const status = document.getElementById("export-status");
    const feedback = document.getElementById("copy-summary-feedback");
    const targetScanId = useSelectedReport && selectedReportScanId ? String(selectedReportScanId) : undefined;
    if (status) status.textContent = "Preparing support summary…";
    try {
      const result = targetScanId !== undefined
        ? await getBridge().copy_support_summary(targetScanId)
        : await getBridge().copy_support_summary();
      if (!result || result.status !== "copied") throw new Error(result && result.message || "The summary could not be copied.");
      if (status) status.textContent = "Copied support summary to the clipboard.";
      showHudToast("Support summary copied to clipboard");
      if (feedback) feedback.hidden = false;
      if (copyFeedbackTimer) clearTimeout(copyFeedbackTimer);
      copyFeedbackTimer = setTimeout(() => {
        if (feedback) feedback.hidden = true;
      }, 2000);
    } catch (error) {
      if (feedback) feedback.hidden = true;
      if (status) status.textContent = error.message || "The summary could not be copied.";
      showHudToast(error.message || "Copy failed", true);
    }
  }

  function updateAlert() {
    const alert = document.getElementById("network-alert");
    if (!alert) return;
    const activePage = document.querySelector("[data-page]:not([hidden])")?.dataset.page || "dashboard";
    const showOnPage = activePage === "dashboard" || activePage === "ping-test";
    const reachable = devices.filter(isReachableDevice);
    const latency = reachable.map((device) => number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms)).filter((v) => v !== null);
    const loss = reachable.map((device) => number(device.packet_loss_pct ?? device.packet_loss)).filter((v) => v !== null);
    const maxLatency = latency.length ? Math.max(...latency) : 0;
    const maxLoss = loss.length ? Math.max(...loss) : 0;
    const wanDown = latestWanStatus && latestWanStatus.internet_reachable === false;
    if (!showOnPage || !latestScan || (!wanDown && maxLatency < 80 && maxLoss < 5)) {
      alert.hidden = true;
      return;
    }
    alert.hidden = false;
    if (wanDown) {
      setText("network-alert-title", "Router reachable, but no internet connection");
      setText("network-alert-message", "Your local devices responded, but internet probes could not reach the web.");
    } else if (maxLoss >= 5) {
      setText("network-alert-title", "Packet loss detected");
      setText("network-alert-message", `Some network checks did not get a response. Loss reached ${formatNumber(maxLoss)}%.`);
    } else {
      setText("network-alert-title", "Some devices are responding slowly");
      setText("network-alert-message", `The slowest average response was ${Math.round(maxLatency)} ms. Calls and games may lag.`);
    }
  }

  function showActionStatus(message, tone = "warn") {
    const alert = document.getElementById("network-alert");
    const safeTone = ["ok", "warn", "bad", "info"].includes(tone) ? tone : "warn";
    alert.className = `alert-banner alert-${safeTone}`;
    alert.hidden = false;
    const iconBox = alert.querySelector(".alert-icon");
    if (iconBox) {
      iconBox.innerHTML = icon(
        safeTone === "bad" ? "x-circle"
          : safeTone === "ok" ? "check-circle"
            : safeTone === "info" ? "info-circle" : "alert-triangle",
      );
    }
    setText("network-alert-title", safeTone === "bad" ? "Could not complete" : safeTone === "ok" ? "Done" : "Notice");
    setText("network-alert-message", message);
  }

  async function initializeBridge() {
    if (initialized) return;
    initialized = true;
    try {
      api = getBridge();
      const state = await api.get_initial_state();
      if (state && state.status === "closed") throw new Error("The local BLIP window is closing.");
      updateState(state);
    } catch (error) {
      initialized = false;
      setConnectionStatus("Bridge unavailable", "bad");
      showActionStatus(error.message || "The local Python bridge could not be reached.");
    }
  }

  function setup() {
    renderLiveChart();
    renderScore();
    renderSummaryMetrics();
    renderReadiness();
    renderRadar({});
    renderTrend();
    renderInsights();
    renderDevices();
    renderReports();
    renderSecurity();
    document.querySelectorAll("[data-page-target]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        navigateToPage(button.dataset.pageTarget);
      });
    });
    document.querySelector("[data-dismiss-alert]")?.addEventListener("click", () => {
      const alert = document.getElementById("network-alert");
      if (alert) alert.hidden = true;
    });
    document.getElementById("scan-button").addEventListener("click", startScan);
    document.addEventListener("click", (event) => {
      const triggerButton = event.target.closest && event.target.closest("[data-trigger-id]");
      if (triggerButton) {
        const forwarded = document.getElementById(triggerButton.dataset.triggerId);
        if (forwarded) forwarded.click();
        return;
      }
      if (event.target.closest("[data-empty-scan]")) startScan();
      if (event.target.closest("[data-empty-security]")) {
        const select = document.getElementById("security-device");
        rescanSecurityPorts(select ? select.value : "");
      }
    });
    document.getElementById("cancel-scan-button").addEventListener("click", cancelScan);
    document.getElementById("download-report-button").addEventListener("click", () => exportReport("pdf", false));
    document.getElementById("export-pdf-button").addEventListener("click", () => exportReport("pdf", true));
    document.getElementById("export-html-button").addEventListener("click", () => exportReport("html", true));
    document.getElementById("copy-summary-button").addEventListener("click", () => copySupportSummary(true));
    document.getElementById("device-search")?.addEventListener("input", renderDevices);
    document.getElementById("device-sort")?.addEventListener("change", (event) => {
      sortKey = event.target.value || "ip_address";
      sortDirection = "asc";
      renderDevices();
    });
    document.querySelectorAll("[data-device-filter]").forEach((button) => {
      button.addEventListener("click", () => {
        deviceFilter = button.dataset.deviceFilter || "all";
        document.querySelectorAll("[data-device-filter]").forEach((segment) => {
          const active = segment === button;
          segment.classList.toggle("is-active", active);
          segment.setAttribute("aria-pressed", String(active));
        });
        renderDevices();
      });
    });
    document.getElementById("inspector-close")?.addEventListener("click", () => closeDeviceInspector(true));
    document.getElementById("inspector-nickname-form")?.addEventListener("submit", saveInspectorNickname);
    document.getElementById("inspector-vendor-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      saveInspectorVendor(null);
    });
    document.getElementById("inspector-vendor-clear")?.addEventListener("click", () => {
      saveInspectorVendor("");
    });
    document.getElementById("inspector-open-live-watch")?.addEventListener("click", () => {
      const device = inspectedDevice();
      const ip = device && String(device.ip_address || "");
      if (!ip) return;
      const select = document.getElementById("live-watch-target");
      if (select) {
        if (!Array.from(select.options).some((opt) => opt.value === ip)) {
          select.add(new Option(`${deviceName(ip)} · ${ip}`, ip));
        }
        if (select.value !== ip) {
          liveHistory = [];
          select.value = ip;
        }
      }
      navigateToPage("ping-test");
      requestAnimationFrame(() => renderLiveChart());
    });
    document.getElementById("inspector-scan-ports")?.addEventListener("click", async () => {
      const device = inspectedDevice();
      const ip = device && String(device.ip_address || "");
      if (!ip) return;
      inspectorPendingPortIp = ip;
      renderDeviceInspector(device);
      try {
        await startPortScan(ip);
      } catch (_error) {
        inspectorPendingPortIp = "";
        renderDeviceInspector(device);
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      const inspector = document.getElementById("device-inspector");
      const popover = document.getElementById("help-popover");
      const nicknameOpen = document.getElementById("nickname-modal")?.open;
      const alertOpen = document.getElementById("alert-dialog")?.open;
      if (inspector && !inspector.hidden && (!popover || popover.hidden) && !nicknameOpen && !alertOpen) {
        event.preventDefault();
        closeDeviceInspector(true);
      }
    });
    document.querySelectorAll(".th-sort").forEach((button) => {
      button.addEventListener("click", () => {
        const nextKey = button.dataset.sortKey || "ip_address";
        if (sortKey === nextKey) {
          sortDirection = sortDirection === "asc" ? "desc" : "asc";
        } else {
          sortKey = nextKey;
          sortDirection = "asc";
        }
        renderDevices();
      });
    });
    document.querySelectorAll("[data-trend-mode]").forEach((button) => {
      button.addEventListener("click", () => {
        trendMode = button.dataset.trendMode === "previous" ? "previous" : "typical";
        document.querySelectorAll("[data-trend-mode]").forEach((segment) => {
          const active = segment === button;
          segment.classList.toggle("is-active", active);
          segment.setAttribute("aria-pressed", String(active));
        });
        renderTrend();
      });
    });
    document.getElementById("live-watch-start").addEventListener("click", startLiveWatch);
    document.getElementById("live-watch-stop").addEventListener("click", stopLiveWatch);
    document.getElementById("ping-once-button")?.addEventListener("click", pingOnce);
    document.getElementById("ping-once-clear")?.addEventListener("click", () => {
      pingOnceResults = [];
      renderPingOnceTable();
    });
    document.getElementById("clear-results-button")?.addEventListener("click", async () => {
      const confirmed = await openAlertDialog({
        title: "Clear saved results?",
        message: "This removes scan history, device nicknames, and expected-finding marks from this PC.",
        tone: "warn",
        confirmLabel: "Clear",
        cancelLabel: "Cancel",
        destructive: true,
      });
      if (!confirmed) return;
      try {
        const result = await getBridge().clear_results();
        if (result && result.status === "closed") throw new Error("The local BLIP window is closing.");
        if (result && result.status === "error") throw new Error(result.message || "Could not clear saved results.");
        liveHistory = [];
        pingOnceResults = [];
        securityResults.clear();
        trustedDevices.clear();
        expectedFindings.clear();
        deviceHistoryCache.clear();
        inspectedDeviceKey = "";
        selectedReportScanId = null;
        selectedReportData = null;
        selectedSecurityFindingKey = "";
        latestScanComparison = null;
        setScanRunning(false);
        setLiveWatchState(false);
        document.querySelectorAll(".troubleshoot-step").forEach((step) => {
          step.classList.remove("is-complete", "is-failed", "is-limited");
          setPill(step.querySelector(".status-pill"), "Not checked", "neutral");
          const latNode = step.querySelector("[data-hop-latency]");
          if (latNode) latNode.textContent = "— ms";
        });
        setResultPanel("Click Check connection for a 3-step diagnosis and plain-English fix.", [], "Ready to test");
        closeDeviceInspector(false);
        updateState((result && result.state) || {});
        renderPingOnceTable();
        renderLiveChart();
        setConnectionStatus("Ready", "neutral");
        showHudToast("Saved results cleared");
      } catch (error) {
        openAlertDialog({
          title: "Could not clear results",
          message: error.message || "Unable to clear saved results.",
          tone: "bad",
          confirmLabel: "OK",
        });
      }
    });
    document.getElementById("live-watch-target")?.addEventListener("change", () => {
      if (!liveHistory.length) renderLiveChart();
    });
    document.querySelector("[data-dismiss-live-alert]")?.addEventListener("click", () => {
      liveAlertDismissed = true;
      document.getElementById("live-watch-alert").hidden = true;
    });
    document.querySelectorAll("[data-live-interval]").forEach((button) => {
      button.addEventListener("click", async () => {
        const nextInterval = Number(button.dataset.liveInterval) === 2 ? 2 : 1;
        if (nextInterval === liveWatchInterval) return;
        liveWatchInterval = nextInterval;
        document.querySelectorAll("[data-live-interval]").forEach((segment) => {
          const active = segment === button;
          segment.classList.toggle("is-active", active);
          segment.setAttribute("aria-pressed", String(active));
        });
        if (liveWatchRunning) {
          await stopLiveWatch();
          await startLiveWatch();
        }
      });
    });
    const liveChartEl = document.getElementById("live-chart");
    if (liveChartEl && typeof ResizeObserver === "function") {
      liveChartObserver = new ResizeObserver(() => {
        const w = liveChartEl.clientWidth;
        const h = liveChartEl.clientHeight;
        if (w > 0 && h > 0 && (w !== lastLiveChartWidth || h !== lastLiveChartHeight)) {
          renderLiveChart();
        }
      });
      liveChartObserver.observe(liveChartEl);
    }
    const trendChartEl = document.getElementById("trend-chart");
    if (trendChartEl && typeof ResizeObserver === "function") {
      trendChartObserver = new ResizeObserver(() => {
        const w = trendChartEl.clientWidth;
        const h = trendChartEl.clientHeight;
        if (w > 0 && h > 0 && (w !== lastTrendWidth || h !== lastTrendHeight)) {
          renderTrend();
        }
      });
      trendChartObserver.observe(trendChartEl);
    }
    document.getElementById("dashboard-check-button")?.addEventListener("click", () => runTroubleshoot(false));
    document.getElementById("security-check-button").addEventListener("click", () => rescanSecurityPorts(document.getElementById("security-device").value));
    document.getElementById("security-device").addEventListener("change", renderSecurity);
    document.querySelectorAll("[data-security-filter]").forEach((button) => {
      button.addEventListener("click", () => {
        securitySeverityFilter = button.dataset.securityFilter || "all";
        renderSecurity();
      });
    });
    document.getElementById("security-recommendations-toggle")?.addEventListener("click", () => {
      const nextCollapsed = !Boolean(securityGroupCollapsed.recommendations);
      securityGroupCollapsed.recommendations = nextCollapsed;
      const toggle = document.getElementById("security-recommendations-toggle");
      const body = document.getElementById("security-recommendations-body");
      if (toggle) toggle.setAttribute("aria-expanded", String(!nextCollapsed));
      if (body) body.hidden = nextCollapsed;
    });
    document.getElementById("security-detail-expected-btn")?.addEventListener("click", toggleSelectedFindingExpected);
    document.getElementById("security-detail-recheck-btn")?.addEventListener("click", recheckSelectedFindingPort);
    const nicknameModal = document.getElementById("nickname-modal");
    document.getElementById("nickname-form").addEventListener("submit", saveNickname);
    document.querySelectorAll("[data-nickname-cancel]").forEach((button) => {
      button.addEventListener("click", () => nicknameModal.close());
    });
    nicknameModal.addEventListener("click", (event) => {
      if (event.target === nicknameModal) nicknameModal.close();
    });
    nicknameModal.addEventListener("keydown", (event) => {
      trapTabFocus(nicknameModal, event);
    });
    nicknameModal.addEventListener("close", () => {
      if (lastFocusedNicknameTrigger && typeof lastFocusedNicknameTrigger.focus === "function" && lastFocusedNicknameTrigger.isConnected) {
        lastFocusedNicknameTrigger.focus();
      }
      lastFocusedNicknameTrigger = null;
    });

    const alertDialog = document.getElementById("alert-dialog");
    document.getElementById("alert-dialog-confirm").addEventListener("click", () => closeAlertDialog(true));
    document.getElementById("alert-dialog-cancel").addEventListener("click", () => closeAlertDialog(false));
    alertDialog.addEventListener("click", (event) => {
      if (event.target === alertDialog) closeAlertDialog(false);
    });
    alertDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      closeAlertDialog(false);
    });
    alertDialog.addEventListener("keydown", (event) => {
      trapTabFocus(alertDialog, event);
      if (event.key === "Enter" && !event.target.closest("button")) {
        event.preventDefault();
        closeAlertDialog(true);
      }
    });

    const helpPopover = document.getElementById("help-popover");
    document.querySelectorAll("[data-help-open]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        openHelpPopover(button);
      });
    });
    helpPopover.querySelectorAll("[data-help-close]").forEach((button) => {
      button.addEventListener("click", () => closeHelpPopover(true));
    });
    helpPopover.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeHelpPopover(true);
        return;
      }
      trapTabFocus(helpPopover, event);
    });
    document.addEventListener("pointerdown", (event) => {
      if (helpPopover && !helpPopover.hidden) {
        if (!helpPopover.contains(event.target) && !event.target.closest("[data-help-open]")) {
          closeHelpPopover(false);
        }
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && helpPopover && !helpPopover.hidden) {
        event.preventDefault();
        closeHelpPopover(true);
      }
    });
    window.addEventListener("resize", () => {
      if (helpPopover && !helpPopover.hidden) {
        positionHelpPopover(lastFocusedHelpTrigger || document.getElementById("radar-help-button"), helpPopover);
      }
    });
    initTooltips();

    window.addEventListener("blip:scan-started", (event) => {
      const detail = event.detail || {};
      if (detail.ip_address || detail.subnet || detail.network_cidr || detail.gateway_ip) {
        networkInfo = {
          ip_address: detail.ip_address || networkInfo.ip_address || "",
          subnet: detail.network_cidr || detail.subnet || networkInfo.subnet || "",
          gateway_ip: detail.gateway_ip || networkInfo.gateway_ip || "",
        };
        renderHeader();
        populateDeviceSelect("live-watch-target", "Select a scanned device", true);
      }
      setScanRunning(true);
    });
    window.addEventListener("blip:scan-progress", (event) => handleScanProgress(event.detail || {}));
    window.addEventListener("blip:scan-cancelling", () => setText("scan-progress-label", "Stopping scan…"));
    window.addEventListener("blip:scan-complete", (event) => handleScanComplete(event.detail || {}));
    window.addEventListener("blip:scan-error", (event) => {
      setScanRunning(false);
      setConnectionStatus("Scan failed", "bad");
      openAlertDialog({
        title: "Network scan failed",
        message: event.detail && event.detail.message || "No active private network could be scanned.",
        tone: "bad",
        confirmLabel: "OK",
      });
    });
    window.addEventListener("blip:troubleshoot-complete", (event) => handleTroubleshoot(event.detail || {}));
    window.addEventListener("blip:troubleshoot-error", (event) => {
      const scoreBtn = document.getElementById("score-troubleshoot-button");
      const dashBtn = document.getElementById("dashboard-check-button");
      if (scoreBtn) scoreBtn.disabled = false;
      if (dashBtn) dashBtn.disabled = false;
      setResultPanel(event.detail && event.detail.message || "The connection check failed.", []);
    });
    window.addEventListener("blip:live-watch-tick", (event) => renderLiveTick(event.detail || {}));
    window.addEventListener("blip:live-watch-error", (event) => {
      setLiveWatchState(false);
      showActionStatus(event.detail && event.detail.message || "Live Watch stopped unexpectedly.");
    });
    window.addEventListener("blip:port-scan-complete", (event) => {
      const result = event.detail || {};
      const ip = String(result.ip_address || "");
      if (inspectorPendingPortIp && ip && inspectorPendingPortIp === ip) {
        inspectorPendingPortIp = "";
      }
      if (pendingPortScan && ip && pendingPortScan === ip) {
        pendingPortScan = null;
      } else if (pendingPortScan && ip && pendingPortScan !== ip && !result.state) {
        return;
      }
      securityResults.set(ip, normalizePorts(result.open_ports));
      if (result.state && typeof result.state === "object") {
        updateState(result.state, { preserveMeta: true });
      } else {
        renderSecurity();
      }
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
    });
    window.addEventListener("blip:port-scan-error", (event) => {
      inspectorPendingPortIp = "";
      pendingPortScan = null;
      renderSecurity();
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
      showActionStatus(event.detail && event.detail.message || "The device port check failed.");
    });

    if (window.pywebview && window.pywebview.api) initializeBridge();
    else window.addEventListener("pywebviewready", initializeBridge, { once: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setup, { once: true });
  } else {
    setup();
  }
})();