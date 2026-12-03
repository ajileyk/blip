(() => {
  "use strict";

  const RING_CIRCUMFERENCE = 326.73;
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
    { key: "video_calls", label: "Video calls" },
    { key: "online_gaming", label: "Online gaming" },
    { key: "hd_streaming", label: "HD streaming" },
    { key: "web_browsing", label: "Web browsing" },
  ];
  const PORT_DETAILS = {
    21: { service: "FTP", risk: "High", meaning: "FTP can expose file transfers without encryption.", fix: "Turn FTP off if you don't use it. If needed, use an encrypted alternative and restrict access." },
    22: { service: "SSH", risk: "Medium", meaning: "SSH allows remote command-line access to this device.", fix: "Keep it only if needed, use key-based access, and install device updates." },
    23: { service: "Telnet", risk: "High", meaning: "Telnet allows remote access without encrypting login details.", fix: "Turn Telnet off and use a secure remote-access option only when required." },
    25: { service: "SMTP", risk: "Medium", meaning: "SMTP is used to send email and may be intended on a mail server.", fix: "If this device isn't a mail server, disable the service or restrict it to trusted devices." },
    53: { service: "DNS", risk: "Info", meaning: "DNS helps devices look up internet addresses and is often expected on routers.", fix: "Leave it enabled if your router provides DNS. Review the router's access settings if unexpected." },
    80: { service: "HTTP", risk: "Medium", meaning: "HTTP can provide a web page or device settings without an encrypted connection.", fix: "Use HTTPS for administration when available, and disable the web service if you don't need it." },
    135: { service: "Microsoft RPC", risk: "Medium", meaning: "Windows uses RPC for some local network services.", fix: "Keep Windows and the device firewall up to date. Restrict access to your private network." },
    139: { service: "NetBIOS", risk: "Medium", meaning: "NetBIOS can support older Windows file and printer sharing.", fix: "Disable legacy sharing if unused, and keep file sharing limited to trusted networks." },
    443: { service: "HTTPS", risk: "Info", meaning: "HTTPS is commonly used for secure web pages and device administration.", fix: "This is often expected. Keep the service updated and review it only if you don't recognize it." },
    445: { service: "SMB", risk: "High", meaning: "SMB provides Windows file and printer sharing to other devices.", fix: "Turn off file sharing if unused, and restrict SMB to trusted devices on your private network." },
    3306: { service: "MySQL", risk: "High", meaning: "MySQL accepts database connections from other devices.", fix: "Restrict database access to trusted devices or disable the service if it isn't needed." },
    3389: { service: "Remote Desktop", risk: "High", meaning: "Remote Desktop allows other devices to control this Windows device.", fix: "Disable Remote Desktop if unused. If needed, restrict access and use strong account security." },
    5900: { service: "VNC", risk: "High", meaning: "VNC can allow another device to view or control this device remotely.", fix: "Disable VNC if unused. If needed, secure it with authentication and restrict who can connect." },
    8080: { service: "Alternate HTTP", risk: "Medium", meaning: "A web service is listening on an alternate port and may expose settings or content.", fix: "Check which app uses this service. Disable it if unneeded and restrict access if it is an admin page." },
  };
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

  function formatDate(value) {
    if (!value) return "Not yet scanned";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return String(value);
    return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(parsed);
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
    if (!target || !target.dataset) return "";
    if (target.dataset.tooltip) return target.dataset.tooltip;
    if (target.dataset.tooltipCollapsed && window.innerWidth <= 900) {
      return target.dataset.tooltipCollapsed;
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
    const mark = document.createElement("span");
    mark.className = "status-glyph";
    mark.setAttribute("aria-hidden", "true");
    const iconName = tone === "ok" ? "check-circle"
      : tone === "warn" ? "alert-triangle"
        : tone === "bad" ? "x-circle"
          : tone === "info" ? "info-circle" : "clock";
    mark.innerHTML = icon(iconName);
    const text = document.createElement("span");
    text.textContent = label;
    element.replaceChildren(mark, text);
  }

  function statusStyle(status) {
    const value = String(status || "").toLowerCase();
    if (["healthy", "ready", "connected", "saved", "copied", "all clear", "excellent", "good"].includes(value)) {
      return { tone: "ok" };
    }
    if (["slow", "limited", "warning", "checking", "fair", "review findings"].includes(value)) {
      return { tone: "warn" };
    }
    if (["unreachable", "not ready", "failed", "error", "needs attention"].includes(value)) {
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
    setPill(document.getElementById("connection-status"), label, tone);
  }

  function updateState(state) {
    if (!state || typeof state !== "object") throw new Error("BLIP returned an invalid initial state.");
    latestScan = state.latest_scan || null;
    devices = Array.isArray(latestScan && latestScan.devices) ? latestScan.devices.slice() : [];
    scanHistory = Array.isArray(state.history) ? state.history.slice() : latestScan ? [latestScan] : [];
    actionPlan = state.action_plan || {};
    trendPoints = Array.isArray(state.trend_points) ? state.trend_points.slice() : [];
    nicknames = state.nicknames && typeof state.nicknames === "object" ? state.nicknames : {};
    sharedCopy = state.copy && typeof state.copy === "object" ? state.copy : {};
    glossaryItems = Array.isArray(state.glossary) ? state.glossary.slice() : [];
    insights = Array.isArray(state.insights) ? state.insights : [];
    radarDetails = state.radar_details && typeof state.radar_details === "object" ? state.radar_details : {};
    networkInfo = state.network_info && typeof state.network_info === "object" ? { ...state.network_info } : {};
    if (state.gateway_ip && !networkInfo.gateway_ip) networkInfo.gateway_ip = state.gateway_ip;
    if (state.network_cidr && !networkInfo.subnet) networkInfo.subnet = state.network_cidr;
    renderSharedCopy();
    renderAll(state.radar_axes || {});
  }

  function renderSharedCopy() {
    const buttons = sharedCopy.buttons || {};
    [
      ["scan-button", buttons.scan_network],
      ["cancel-scan-button", buttons.cancel],
      ["export-pdf-button", buttons.export_pdf],
      ["toolbar-export-pdf-button", buttons.export_pdf],
      ["export-html-button", buttons.export_html],
      ["toolbar-export-html-button", buttons.export_html],
      ["copy-summary-button", buttons.copy_summary],
      ["toolbar-copy-summary-button", buttons.copy_summary],
      ["live-watch-start", buttons.start],
      ["troubleshoot-button", buttons.check_connection],
      ["security-check-button", buttons.check_security],
    ].forEach(([id, label]) => {
      const target = document.getElementById(id);
      const labelNode = target && (target.querySelector(".action-copy strong") || target.querySelector("span"));
      if (labelNode && label) labelNode.textContent = label;
    });
    if (sharedCopy.help_modal_title) setText("help-title", sharedCopy.help_modal_title);
    if (sharedCopy.help_modal_intro) setText("help-intro", sharedCopy.help_modal_intro);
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
    renderHeader();
    renderScore();
    renderSummaryMetrics();
    renderReadiness();
    renderRadar(radarAxes);
    renderTrend();
    renderInsights();
    renderActions();
    renderDevices();
    populateDeviceSelect("live-watch-target", "Select a scanned device", true);
    populateDeviceSelect("security-device", "Choose a device");
    renderReports();
    renderSecurity();
    updateAlert();
  }

  function renderHeader() {
    setConnectionStatus(latestScan ? "Scan complete" : "Ready to scan", "ok");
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
      setPill(deviceCountPill, countLabel, latestScan ? "ok" : "neutral");
      if (deviceCountPill.lastElementChild) deviceCountPill.lastElementChild.id = "device-count";
    }
  }

  function renderSummaryMetrics() {
    const latencies = devices
      .map((device) => number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms))
      .filter((value) => value !== null);
    const losses = devices
      .map((device) => number(device.packet_loss_pct ?? device.packet_loss))
      .filter((value) => value !== null);
    const averageLatency = latencies.length
      ? latencies.reduce((sum, value) => sum + value, 0) / latencies.length : null;
    const averageLoss = losses.length
      ? losses.reduce((sum, value) => sum + value, 0) / losses.length : null;
    setText("summary-device-count", latestScan ? String(devices.length) : "—");
    setText("summary-latency", averageLatency === null ? "—" : `${formatNumber(averageLatency)} ms`);
    setText("summary-packet-loss", averageLoss === null ? "—" : `${formatNumber(averageLoss)}%`);
  }

  function scoreValue() {
    return number(actionPlan.health && actionPlan.health.score)
      ?? number(latestScan && latestScan.health_score);
  }

  function renderScore() {
    const score = scoreValue();
    const scoreElement = document.getElementById("health-score");
    const ring = document.getElementById("health-ring-progress");
    const scoreBox = document.querySelector(".score-value");
    const scoreCard = document.querySelector(".score-card");
    if (score === null) {
      scoreCard.classList.add("is-empty");
      scoreElement.textContent = "—";
      ring.setAttribute("stroke", "var(--primary)");
      ring.setAttribute("stroke-dashoffset", String(RING_CIRCUMFERENCE));
      scoreBox.setAttribute("aria-label", "No network health score yet");
      setText("health-label", "Ready when you are");
      setText("health-description", "Run a scan to measure response times, stability, and device health.");
      setPill(scoreCard.querySelector(".card-heading .status-pill"), "Not checked", "neutral");
      return;
    }
    scoreCard.classList.remove("is-empty");
    const target = Math.round(clamp(score, 0, 100));
    const health = actionPlan.health || {};
    const label = health.label || scoreLabel(target);
    const tone = target >= 85 ? "var(--ok-solid)" : target >= 70 ? "var(--warn-solid)" : "var(--bad-solid)";
    ring.setAttribute("stroke", tone);
    if (scoreBox) scoreBox.setAttribute("aria-label", `Network health score ${target} out of 100`);
    setText("health-label", label);
    setText(
      "health-description",
      actionPlan.trend_summary || "Based on average latency, packet loss, and reachable devices.",
    );
    const pill = document.querySelector(".score-card .card-heading .status-pill");
    const style = statusStyle(scoreLabel(target));
    setPill(pill, label, style.tone);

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

  function scoreLabel(score) {
    if (score >= 85) return "Excellent";
    if (score >= 70) return "Good";
    if (score >= 50) return "Fair";
    return "Needs Attention";
  }

  function renderReadiness() {
    const readiness = actionPlan.health && actionPlan.health.activity_readiness;
    document.querySelectorAll(".readiness-tile").forEach((tile, index) => {
      const item = READINESS[index];
      const status = readiness && item && readiness[item.key] && readiness[item.key].status;
      if (!status) {
        setPill(tile.querySelector(".status-pill"), "Not checked", "neutral");
      } else {
        const style = statusStyle(status);
        setPill(tile.querySelector(".status-pill"), status, style.tone);
      }
    });
  }

  function renderRadar(axes) {
    const target = document.getElementById("radar-chart");
    const values = AXES.map((axis) => latestScan ? number(axes[axis.key]) : null);
    const hasScores = Boolean(latestScan && values.every((value) => value !== null));
    const cx = 160;
    const cy = 108;
    const radius = 66;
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
      { x: 160, y: 26, anchor: "middle" },
      { x: 232, y: 86, anchor: "start" },
      { x: 206, y: 183, anchor: "start" },
      { x: 114, y: 183, anchor: "end" },
      { x: 88, y: 86, anchor: "end" },
    ];
    const axisLabels = AXES.map((axis, index) => {
      const pos = labelCoords[index];
      const fill = hasScores ? "var(--text-secondary)" : "var(--text-muted)";
      return `<text x="${pos.x}" y="${pos.y}" fill="${fill}" font-size="11" font-weight="500" text-anchor="${pos.anchor}">${escapeHtml(axis.label)}</text>`;
    }).join("");
    let scorePolygon = "";
    let vertexDots = "";
    if (hasScores) {
      const vertices = values.map((value, index) => point(index, value));
      scorePolygon = `<polygon points="${pointString(vertices)}" fill="var(--primary-soft)" stroke="var(--primary)" stroke-width="2" stroke-linejoin="round"></polygon>`;
      vertexDots = vertices.map((vertex) =>
        `<circle cx="${vertex.x.toFixed(1)}" cy="${vertex.y.toFixed(1)}" r="3.5" fill="var(--primary)" stroke="var(--card)" stroke-width="1.5"></circle>`
      ).join("");
    }
    target.classList.toggle("is-empty", !hasScores);
    target.innerHTML = `<svg viewBox="0 0 320 208" role="img" aria-labelledby="radar-title-svg radar-desc-svg"><title id="radar-title-svg">Five-axis network health radar chart</title><desc id="radar-desc-svg">${hasScores ? "Network health scores from zero to one hundred." : "Empty pentagon grid for network health scores."}</desc>${grids}${spokes}${axisLabels}${scorePolygon}${vertexDots}</svg>`;
    target.setAttribute("aria-label", hasScores ? "Five-axis network health radar chart" : "Empty five-axis network health radar chart");
    document.querySelectorAll(".radar-axis-row").forEach((row) => {
      const axisKey = row.dataset.axis || "";
      const value = latestScan ? number(axes[axisKey]) : null;
      const clamped = value === null ? null : Math.round(clamp(value, 0, 100));
      const label = row.querySelector("strong");
      const fill = row.querySelector(".radar-axis-track i");
      label.textContent = clamped === null ? "—%" : `${clamped}%`;
      fill.style.width = clamped === null ? "0%" : `${clamped}%`;
      row.dataset.tone = clamped === null ? "neutral" : clamped < 50 ? "bad" : clamped < 70 ? "warn" : "ok";
      row.classList.toggle("is-empty", clamped === null);
      const detail = radarDetails[axisKey];
      const summary = latestScan && detail && detail.summary
        ? String(detail.summary)
        : (AXIS_FALLBACK_TOOLTIPS[axisKey] || "");
      if (summary) {
        row.dataset.tooltip = summary;
        row.tabIndex = 0;
      }
    });
  }

  function renderTrend() {
    const target = document.getElementById("trend-chart");
    const points = trendPoints
      .map((item) => ({ score: number(item.score), timestamp: item.timestamp || "", scan_id: item.scan_id }))
      .filter((item) => item.score !== null)
      .sort((a, b) => String(a.timestamp).localeCompare(String(b.timestamp)))
      .slice(-12);
    const current = scoreValue() ?? (points.length ? points[points.length - 1].score : null);
    if (current !== null && (!points.length || points[points.length - 1].score !== current)) {
      points.push({
        score: current,
        timestamp: latestScan && (latestScan.timestamp || latestScan.started_at) || "",
      });
    }
    const hasPrevious = points.length > 1;
    const previousButton = document.querySelector('[data-trend-mode="previous"]');
    previousButton.disabled = !hasPrevious;
    if (!hasPrevious && trendMode === "previous") trendMode = "typical";
    document.querySelectorAll("[data-trend-mode]").forEach((button) => {
      const active = button.dataset.trendMode === trendMode;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    const width = 600;
    const height = 210;
    const left = 38;
    const right = 584;
    const top = 16;
    const bottom = 180;
    const y = (value) => bottom - clamp(value, 0, 100) * (bottom - top) / 100;
    const grid = [0, 25, 50, 75, 100].map((value) =>
      `<line x1="${left}" y1="${y(value).toFixed(1)}" x2="${right}" y2="${y(value).toFixed(1)}" stroke="var(--hairline)"></line><text x="4" y="${(y(value) + 4).toFixed(1)}" fill="var(--text-muted)" font-size="11">${value}</text>`
    ).join("");
    if (!points.length) {
      target.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Empty score trend chart with score axes"><title>Health score trend</title>${grid}<line x1="${left}" y1="${y(TYPICAL_SCORE).toFixed(1)}" x2="${right}" y2="${y(TYPICAL_SCORE).toFixed(1)}" stroke="var(--chart-secondary)" stroke-width="2" stroke-dasharray="6 5"></line><text x="${left}" y="202" fill="var(--text-muted)" font-size="11">Earlier</text><text x="${right}" y="202" fill="var(--text-muted)" font-size="11" text-anchor="end">Latest</text></svg><aside class="trend-comparison" aria-label="Score comparison"><div class="trend-comparison-tile is-empty"><span>Your score</span><strong>—</strong><small>out of 100</small></div><div class="trend-comparison-tile"><span>Typical home</span><strong>80</strong><small>out of 100</small></div></aside>`;
      target.setAttribute("aria-label", "Empty score trend chart with typical home benchmark");
      setText("trend-comparison-label", "Typical home network: 80");
      return;
    }

    const usePrevious = trendMode === "previous" && hasPrevious;
    const comparison = usePrevious ? points[points.length - 2].score : TYPICAL_SCORE;
    const comparisonLabel = usePrevious ? "Previous scan" : "Typical home network";
    setText("trend-comparison-label", `${comparisonLabel}: ${Math.round(comparison)}`);
    const coords = points.map((item, index) => ({
      ...item,
      x: points.length === 1 ? (left + right) / 2 : left + index * (right - left) / (points.length - 1),
      y: y(item.score),
    }));
    const line = coords.length === 1
      ? [{ x: left, y: coords[0].y }, { x: right, y: coords[0].y }]
      : coords;
    const path = smoothPath(line);
    const area = `${path} L ${line[line.length - 1].x.toFixed(1)} ${bottom} L ${line[0].x.toFixed(1)} ${bottom} Z`;
    const dots = coords.map((item) => {
      const label = `${formatDate(item.timestamp)} · ${Math.round(item.score)} out of 100`;
      return `<circle cx="${item.x.toFixed(1)}" cy="${item.y.toFixed(1)}" r="4" fill="var(--primary)" stroke="var(--card)" stroke-width="2"><title>${escapeHtml(label)}</title></circle>`;
    }).join("");
    const endLabels = [coords[0], coords[coords.length - 1]].map((item, index) =>
      `<text x="${index ? right : left}" y="202" text-anchor="${index ? "end" : "start"}" fill="var(--text-muted)" font-size="11">${escapeHtml(item.timestamp ? formatDate(item.timestamp) : "Scan")}</text>`
    ).join("");
    target.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="trend-svg-title trend-svg-desc"><title id="trend-svg-title">Health score trend</title><desc id="trend-svg-desc">Recent health scores compared with ${escapeHtml(comparisonLabel)} at ${Math.round(comparison)}.</desc><defs><linearGradient id="trend-score-gradient" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="var(--primary)" stop-opacity=".28"></stop><stop offset="100%" stop-color="var(--primary)" stop-opacity=".02"></stop></linearGradient></defs>${grid}<line x1="${left}" y1="${y(comparison).toFixed(1)}" x2="${right}" y2="${y(comparison).toFixed(1)}" stroke="var(--chart-secondary)" stroke-width="2" stroke-dasharray="6 5"></line><path d="${area}" fill="url(#trend-score-gradient)"></path><path d="${path}" fill="none" stroke="var(--primary)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"></path>${dots}${endLabels}</svg><aside class="trend-comparison" aria-label="Score comparison"><div class="trend-comparison-tile"><span>Your score</span><strong>${Math.round(current)}</strong><small>out of 100</small></div><div class="trend-comparison-tile"><span>${escapeHtml(usePrevious ? "Previous scan" : "Typical home")}</span><strong>${Math.round(comparison)}</strong><small>out of 100</small></div></aside>`;
    target.setAttribute("aria-label", "Health score area chart and comparison scores");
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
    const statePill = document.getElementById("insights-state");
    const hasScan = Boolean(latestScan);
    emptyState.hidden = hasScan;
    list.hidden = !hasScan;
    if (!hasScan) {
      setPill(statePill, "Waiting for scan", "neutral");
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
    setPill(statePill, `${messages.length} ${messages.length === 1 ? "finding" : "findings"}`, worstTone);
  }

  function renderActions() {
    const container = document.getElementById("recommended-actions");
    const emptyState = document.getElementById("actions-empty-state");
    const hasScan = Boolean(latestScan);
    emptyState.hidden = hasScan;
    container.hidden = !hasScan;
    if (!hasScan) return;
    container.replaceChildren();
    const recommendations = actionPlan.recommendations;
    if (!Array.isArray(recommendations) || !recommendations.length) {
      const row = document.createElement("div");
      row.className = "insight-row insight-ok";
      row.innerHTML = `<span class="insight-symbol" aria-hidden="true">${icon("check-circle")}</span><span>No action is needed based on this scan.</span>`;
      container.append(row);
      return;
    }
    const actions = recommendations.filter((item) => item && item.severity !== "Info").slice(0, 3);
    if (!actions.length) {
      const row = document.createElement("div");
      row.className = "insight-row insight-ok";
      row.innerHTML = `<span class="insight-symbol" aria-hidden="true">${icon("check-circle")}</span><span>You're all set. Nothing needs your attention right now.</span>`;
      container.append(row);
      return;
    }
    actions.forEach((action) => {
      const severity = String(action.severity || "Info").toLowerCase();
      const tone = severity === "high" ? "bad" : severity === "medium" ? "warn" : "info";
      const title = `${action.title || ""} ${action.fix_step || ""}`.toLowerCase();
      const page = action.port !== undefined || /open port|telnet|smb|remote desktop|security/.test(title)
        ? "security"
        : /router|gateway|internet|isp|dns|adapter|connection/.test(title)
          ? "ping-test" : "devices";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "action-row";
      button.dataset.pageTarget = page;
      const badge = document.createElement("span");
      badge.className = `action-icon action-icon-${tone}`;
      badge.innerHTML = icon(severity === "high" ? "x-circle" : severity === "medium" ? "alert-triangle" : "help-circle");
      const copy = document.createElement("span");
      copy.className = "action-copy";
      const heading = document.createElement("strong");
      heading.textContent = String(action.title || action.fix_step || "Recommended action");
      const detail = document.createElement("span");
      detail.textContent = String(action.explanation || action.fix_step || "Review this item on your local network.");
      copy.append(heading, detail);
      const chevron = document.createElement("span");
      chevron.className = "action-chevron-wrap";
      chevron.setAttribute("aria-hidden", "true");
      chevron.innerHTML = icon("chevron-right", "icon action-chevron");
      button.append(badge, copy, chevron);
      button.addEventListener("click", () => {
        navigateToPage(page);
        if (page === "ping-test") runTroubleshoot();
        if (page === "security" && action.ip_address) {
          document.getElementById("security-device").value = String(action.ip_address);
          startPortScan(String(action.ip_address));
        }
      });
      container.append(button);
    });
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
    if (confirmBtn) confirmBtn.textContent = confirmLabel || "OK";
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
      const hostnameText = device.hostname && device.hostname !== "Unknown" ? String(device.hostname).trim() : "";
      const displayName = String(nicknameText || hostnameText || ip || "Unknown device");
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

      const vendorText = String(device.vendor || "Unknown Vendor");
      const vendorSpan = cells[4].querySelector(".vendor-text");
      vendorSpan.textContent = vendorText;
      vendorSpan.dataset.fullText = vendorText;

      const rawType = String(device.device_type || "").toLowerCase();
      const type = ["router", "laptop", "phone", "tv", "iot"].includes(rawType) ? rawType : "devices";
      cells[5].querySelector(".device-type-cell").textContent = typeLabels[type] || "Local";
      cells[6].querySelector(".device-role-cell").textContent = String(device.device_role || "Local Device");

      const range = cells[7].querySelector(".latency-range");
      const marker = cells[7].querySelector(".latency-range-marker");
      const rangeLabel = cells[7].querySelector(".latency-range-label");
      if (average === null) {
        range.classList.add("is-unreachable");
        marker.hidden = true;
        rangeLabel.textContent = "—";
        range.setAttribute("aria-label", "No latency measurement available");
      } else {
        range.classList.remove("is-unreachable");
        marker.hidden = false;
        marker.style.left = `${clamp(average / 200 * 100, 3, 97)}%`;
        rangeLabel.textContent = maximum !== null && maximum !== average
          ? `${formatNumber(average)} / ${formatNumber(maximum)} ms`
          : `${formatNumber(average)} ms`;
        range.setAttribute("aria-label", `Average latency ${formatNumber(average)} milliseconds; maximum ${formatNumber(maximum)} milliseconds`);
      }

      cells[8].textContent = loss === null ? "—" : `${formatNumber(loss)}%`;

      row.setAttribute(
        "aria-label",
        `${displayName}${device.is_new ? ", new device" : ""}, ${ip || "unknown IP"}, ${status}. Click or press Enter to inspect.`,
      );
      row.addEventListener("click", () => {
        if (window.getSelection && window.getSelection().toString().trim()) return;
        openDeviceInspector(device, row);
      });
      row.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openDeviceInspector(device, row);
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
        : `${formatNumber(avg)} ms${max !== null ? ` / max ${formatNumber(max)}` : ""}${loss ? ` · ${formatNumber(loss)}%` : ""}`;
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
    const ports = hasCached ? securityResults.get(ip) : (savedPorts.length ? savedPorts : null);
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
      msg.textContent = "Run Scan Ports to inspect open services on this device.";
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
    const items = ports.map((port) => ({
      port,
      ...(PORT_DETAILS[port] || { service: "Unknown service", risk: "Info" }),
    })).sort((a, b) => riskRank(a.risk) - riskRank(b.risk) || a.port - b.port);
    const hasConcern = items.some((item) => item.risk === "High" || item.risk === "Medium");
    setPill(statePill, `${items.length} open`, hasConcern ? "warn" : "ok");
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
    const displayName = String(device.nickname || device.hostname || device.ip_address || "Device");
    setText("inspector-title", displayName);
    const status = String(device.status || "Healthy");
    setPill(document.getElementById("inspector-status-pill"), status, statusStyle(status).tone);

    const input = document.getElementById("inspector-nickname-input");
    if (input && document.activeElement !== input) {
      input.value = String(device.nickname || "");
    }
    setText("inspector-nickname-status", "");

    const details = document.getElementById("inspector-details");
    if (details) {
      details.replaceChildren();
      const average = number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms);
      const maximum = number(device.max_latency_ms ?? device.max_latency);
      const loss = number(device.packet_loss_pct ?? device.packet_loss);
      [
        ["Hostname", device.hostname || "Unknown", false],
        ["IP address", device.ip_address || "—", true],
        ["MAC address", device.mac_address || "—", true],
        ["Vendor", device.vendor || "Unknown Vendor", false],
        ["Type", typeNames[type] || "Local device", false],
        ["Role", device.device_role || "Local Device", false],
        ["Avg latency", average === null ? "—" : `${formatNumber(average)} ms`, false],
        ["Max latency", maximum === null ? "—" : `${formatNumber(maximum)} ms`, false],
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
      nicknames = result.nicknames || nicknames;
      const canonicalMac = String(result.mac_address || rawMac).trim().toUpperCase().replace(/-/g, ":");
      const updatedNickname = typeof result.nickname === "string" ? result.nickname : nickname;
      device.mac_address = canonicalMac;
      device.nickname = updatedNickname;
      if (result.latest_scan && typeof result.latest_scan === "object") {
        latestScan = result.latest_scan;
        devices = Array.isArray(latestScan.devices) ? latestScan.devices.slice() : devices;
      } else if (Array.isArray(result.devices)) {
        devices = result.devices.slice();
        if (latestScan) latestScan.devices = devices;
      } else {
        devices.forEach((item) => {
          if (String(item.mac_address || "").trim().toUpperCase().replace(/-/g, ":") === canonicalMac) {
            item.mac_address = canonicalMac;
            item.nickname = updatedNickname;
          }
        });
      }
      if (result.action_plan && typeof result.action_plan === "object") actionPlan = result.action_plan;
      if (Array.isArray(result.insights)) insights = result.insights;
      inspectedDeviceKey = canonicalMac;
      renderDevices();
      populateDeviceSelect("live-watch-target", "Select a scanned device", true);
      populateDeviceSelect("security-device", "Choose a device");
      renderSecurity();
      renderInsights();
      renderActions();
      renderReports();
      status.textContent = updatedNickname ? "Saved." : "Nickname cleared.";
    } catch (error) {
      status.textContent = error.message || "Could not save nickname.";
    } finally {
      button.disabled = false;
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
      nicknames = result.nicknames || nicknames;
      const canonicalMac = String(result.mac_address || savedMac).trim().toUpperCase().replace(/-/g, ":");
      const updatedNickname = typeof result.nickname === "string" ? result.nickname : nickname;
      pendingNicknameDevice.mac_address = canonicalMac;
      pendingNicknameDevice.nickname = updatedNickname;
      if (result.latest_scan && typeof result.latest_scan === "object") {
        latestScan = result.latest_scan;
        devices = Array.isArray(latestScan.devices) ? latestScan.devices.slice() : devices;
      } else if (Array.isArray(result.devices)) {
        devices = result.devices.slice();
        if (latestScan) latestScan.devices = devices;
      } else {
        devices.forEach((item) => {
          if (String(item.mac_address || "").trim().toUpperCase().replace(/-/g, ":") === canonicalMac) {
            item.mac_address = canonicalMac;
            item.nickname = updatedNickname;
          }
        });
      }
      if (result.action_plan && typeof result.action_plan === "object") {
        actionPlan = result.action_plan;
      }
      if (Array.isArray(result.insights)) {
        insights = result.insights;
      }
      document.getElementById("nickname-modal").close();
      renderDevices();
      populateDeviceSelect("live-watch-target", "Select a scanned device", true);
      populateDeviceSelect("security-device", "Choose a device");
      renderSecurity();
      renderInsights();
      renderActions();
      renderReports();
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

  function renderReports() {
    const score = scoreValue();
    setText("report-health", score === null ? "— / 100" : `${Math.round(score)} / 100`);
    setText("report-device-count", latestScan ? String(devices.length) : "—");
    const riskyCount = devices.filter((device) => {
      const status = String(device.status || "").toLowerCase();
      const ports = normalizePorts(device.open_ports);
      const hasRiskyPort = ports.some((port) => PORT_DETAILS[port] && PORT_DETAILS[port].risk !== "Info");
      return status === "slow" || status === "unreachable" || hasRiskyPort;
    }).length;
    setText("report-risk-count", latestScan ? String(riskyCount) : "—");
    setText("report-last-scan", latestScan ? formatDate(latestScan.timestamp || latestScan.started_at) : "Not yet scanned");
    setText("report-local-ip", (networkInfo && networkInfo.ip_address) || "Not available");
    setText("report-subnet", latestScan && (latestScan.subnet || latestScan.network) || (networkInfo && networkInfo.subnet) || "Not available");
    setPill(document.getElementById("report-state"), latestScan ? "Ready to export" : "No report yet", latestScan ? "ok" : "neutral");
    setPill(document.getElementById("report-preview-state"), latestScan ? "Updated from latest scan" : "No scan yet", latestScan ? "ok" : "neutral");

    const topActionsList = document.getElementById("report-top-actions");
    if (topActionsList) {
      topActionsList.replaceChildren();
      const topActions = Array.isArray(actionPlan.top_actions) ? actionPlan.top_actions.slice(0, 3) : [];
      if (!latestScan) {
        const emptyItem = document.createElement("li");
        emptyItem.className = "is-empty";
        emptyItem.textContent = "Run a scan to generate prioritized actions.";
        topActionsList.append(emptyItem);
      } else if (topActions.length) {
        topActions.forEach((step) => {
          const item = document.createElement("li");
          item.textContent = String(step);
          topActionsList.append(item);
        });
      } else {
        const clearItem = document.createElement("li");
        clearItem.className = "is-clear";
        clearItem.textContent = "No priority actions needed — your network looks healthy.";
        topActionsList.append(clearItem);
      }
    }

    renderHistory();
    renderGlossary();
  }

  function renderHistory() {
    const empty = document.getElementById("report-history-empty");
    const list = document.getElementById("report-history-list");
    const countPill = document.getElementById("report-history-count");
    if (!empty || !list) return;
    const entries = scanHistory.slice(0, 5);
    setPill(countPill, `${scanHistory.length} ${scanHistory.length === 1 ? "scan" : "scans"}`, entries.length ? "ok" : "neutral");
    empty.hidden = entries.length > 0;
    list.hidden = entries.length === 0;
    if (!entries.length) return;
    list.replaceChildren();
    entries.forEach((entry) => {
      const row = document.createElement("li");
      row.className = "history-row";
      const copy = document.createElement("div");
      copy.className = "history-row-copy";
      const timestamp = document.createElement("strong");
      timestamp.textContent = formatDate(entry.timestamp || entry.started_at);
      const entryDevices = Array.isArray(entry.devices) ? entry.devices : [];
      const meta = document.createElement("span");
      const subnetText = entry.subnet || entry.network || "Local network";
      meta.textContent = `${subnetText} · ${entryDevices.length} ${entryDevices.length === 1 ? "device" : "devices"}`;
      copy.append(timestamp, meta);

      const metrics = document.createElement("div");
      metrics.className = "history-row-metrics";
      let avgLatency = number(entry.avg_latency ?? entry.avg_latency_ms);
      if (avgLatency === null && entryDevices.length) {
        const validLatencies = entryDevices
          .map((device) => number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms))
          .filter((value) => value !== null);
        if (validLatencies.length) {
          avgLatency = validLatencies.reduce((sum, value) => sum + value, 0) / validLatencies.length;
        }
      }
      const latencySpan = document.createElement("span");
      latencySpan.className = "history-latency";
      latencySpan.textContent = avgLatency === null ? "— ms" : `${formatNumber(avgLatency)} ms`;

      const rawScore = number(entry.health_score) ?? (entry === latestScan ? scoreValue() : null);
      const scorePill = document.createElement("span");
      if (rawScore === null) {
        setPill(scorePill, "— / 100", "neutral");
      } else {
        const roundedScore = Math.round(clamp(rawScore, 0, 100));
        setPill(scorePill, `${roundedScore} / 100`, statusStyle(scoreLabel(roundedScore)).tone);
      }
      metrics.append(latencySpan, scorePill);
      row.append(copy, metrics);
      list.append(row);
    });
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

  function renderSecurityConnectivityAlerts() {
    const container = document.getElementById("security-connectivity-list");
    const statePill = document.getElementById("security-connectivity-state");
    if (!container) return;
    container.replaceChildren();
    if (!latestScan) {
      setPill(statePill, "Waiting for scan", "neutral");
      const emptyCopy = document.createElement("p");
      emptyCopy.className = "card-description";
      emptyCopy.textContent = "Run a scan to check for weak connectivity alerts and unreachable hosts.";
      container.append(emptyCopy);
      return;
    }
    const recommendations = Array.isArray(actionPlan.recommendations) ? actionPlan.recommendations : [];
    const connectivityItems = recommendations.filter((item) => {
      if (!item || typeof item !== "object") return false;
      const title = String(item.title || "");
      return title.startsWith("Weak connection:") || title.startsWith("Device not responding:");
    });
    if (!connectivityItems.length) {
      setPill(statePill, "All clear", "ok");
      const clearRow = document.createElement("div");
      clearRow.className = "insight-row insight-ok";
      const marker = document.createElement("span");
      marker.className = "insight-symbol";
      marker.setAttribute("aria-hidden", "true");
      marker.innerHTML = icon("check-circle");
      const msg = document.createElement("span");
      msg.textContent = "No weak connections or unreachable hosts were detected in the latest scan.";
      clearRow.append(marker, msg);
      container.append(clearRow);
      return;
    }
    const hasHigh = connectivityItems.some((item) => String(item.severity || "").toLowerCase() === "high");
    setPill(statePill, `${connectivityItems.length} ${pluralize(connectivityItems.length, "alert")}`, hasHigh ? "bad" : "warn");
    connectivityItems.forEach((item) => {
      const severity = String(item.severity || "Medium");
      const tone = severity.toLowerCase() === "high" ? "bad" : "warn";
      const row = document.createElement("article");
      row.className = `finding-row finding-${tone}`;
      const marker = document.createElement("span");
      marker.className = `finding-icon finding-icon-${tone}`;
      marker.innerHTML = icon(tone === "bad" ? "x-circle" : "alert-triangle");
      const copy = document.createElement("div");
      copy.className = "finding-copy";
      const titleRow = document.createElement("div");
      titleRow.className = "finding-heading";
      const title = document.createElement("strong");
      title.textContent = String(item.title || "Connectivity alert");
      const risk = document.createElement("span");
      setPill(risk, tone === "bad" ? "Unreachable" : "Weak link", tone);
      titleRow.append(title, risk);
      const detailsPanel = document.createElement("div");
      detailsPanel.className = "finding-details";
      [
        ["What this means", String(item.explanation || "")],
        ["How to fix it", String(item.fix_step || "")],
      ].forEach(([label, text]) => {
        if (!text) return;
        const detail = document.createElement("div");
        detail.className = "finding-detail";
        const detailLabel = document.createElement("strong");
        detailLabel.textContent = label;
        const description = document.createElement("p");
        description.textContent = text;
        detail.append(detailLabel, description);
        detailsPanel.append(detail);
      });
      copy.append(titleRow, detailsPanel);
      row.append(marker, copy);
      container.append(row);
    });
  }

  function renderSecurity() {
    renderSecurityConnectivityAlerts();
    const list = document.getElementById("port-findings");
    const empty = document.getElementById("security-empty-state");
    const select = document.getElementById("security-device");
    const selected = select.value;
    const newDevices = devices.filter((device) => device.is_new);
    document.getElementById("security-new-devices").hidden = newDevices.length === 0;
    setText("new-device-heading", `${newDevices.length} new ${pluralize(newDevices.length, "device")}`);
    const saved = devices.filter((device) => Array.isArray(device.open_ports) && device.open_ports.length);
    let result = null;
    if (selected && securityResults.has(selected)) {
      result = { ip: selected, name: deviceName(selected), ports: securityResults.get(selected) };
    } else if (selected) {
      const matched = saved.find((device) => device.ip_address === selected);
      if (matched) {
        result = { ip: matched.ip_address, name: matched.nickname || matched.hostname || matched.ip_address, ports: matched.open_ports };
      }
    } else if (saved.length) {
      const firstIp = String(saved[0].ip_address || "");
      if (firstIp && Array.from(select.options).some((option) => option.value === firstIp)) {
        select.value = firstIp;
      }
      result = { ip: firstIp, name: saved[0].nickname || saved[0].hostname || firstIp, ports: saved[0].open_ports };
    }
    if (!result) {
      list.hidden = true;
      empty.hidden = false;
      ["high-risk-count", "medium-risk-count", "info-risk-count"].forEach((id) => setText(id, "—"));
      setPill(document.getElementById("security-state"), "Not checked", "neutral");
      return;
    }
    const details = normalizePorts(result.ports).map((port) => ({
      port,
      ...(PORT_DETAILS[port] || {
        service: "Unknown service",
        risk: "Info",
        meaning: "A service is accepting connections on this port. Its purpose depends on the device and its settings.",
        fix: "Check the device's settings if you don't recognize this service. Disable it if you don't need it.",
      }),
    }));
    const high = details.filter((item) => item.risk === "High").length;
    const medium = details.filter((item) => item.risk === "Medium").length;
    const info = details.length - high - medium;
    setText("high-risk-count", String(high));
    setText("medium-risk-count", String(medium));
    setText("info-risk-count", String(info));
    setPill(document.getElementById("security-state"), high || medium ? "Review findings" : "All clear", high || medium ? "warn" : "ok");
    empty.hidden = true;
    list.hidden = false;
    list.replaceChildren();
    if (!details.length) {
      const clear = document.createElement("div");
      clear.className = "insight-row insight-ok";
      const marker = document.createElement("span");
      marker.className = "insight-symbol";
      marker.innerHTML = icon("check-circle");
      const message = document.createElement("span");
      message.textContent = `No common open ports were found on ${result.name}.`;
      clear.append(marker, message);
      list.append(clear);
      return;
    }
    details.sort((a, b) => riskRank(a.risk) - riskRank(b.risk) || a.port - b.port);
    details.forEach((item) => {
      const tone = item.risk === "High" ? "bad" : item.risk === "Medium" ? "warn" : "info";
      const row = document.createElement("article");
      row.className = `finding-row finding-${tone}`;
      const marker = document.createElement("span");
      marker.className = `finding-icon finding-icon-${tone}`;
      marker.innerHTML = icon(tone === "bad" ? "x-circle" : tone === "warn" ? "alert-triangle" : "info-circle");
      const copy = document.createElement("div");
      copy.className = "finding-copy";
      const titleRow = document.createElement("div");
      titleRow.className = "finding-heading";
      const title = document.createElement("strong");
      title.textContent = `${item.service} · Port ${item.port}`;
      const risk = document.createElement("span");
      setPill(risk, `${item.risk} risk`, tone);
      titleRow.append(title, risk);
      const device = document.createElement("span");
      device.className = "finding-device";
      device.textContent = result.name;
      const detailsPanel = document.createElement("div");
      detailsPanel.className = "finding-details";
      [
        ["What this means", item.meaning],
        ["How to fix it", item.fix],
      ].forEach(([label, text]) => {
        const detail = document.createElement("div");
        detail.className = "finding-detail";
        const detailLabel = document.createElement("strong");
        detailLabel.textContent = label;
        const description = document.createElement("p");
        description.textContent = text;
        detail.append(detailLabel, description);
        detailsPanel.append(detail);
      });
      copy.append(titleRow, device, detailsPanel);
      row.append(marker, copy);
      list.append(row);
    });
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
    return device && (device.nickname || device.hostname) || ip;
  }

  async function startPortScan(ip) {
    if (!ip) {
      setPill(document.getElementById("security-state"), "Choose a device", "warn");
      document.getElementById("security-device")?.focus();
      return;
    }
    pendingPortScan = ip;
    setPill(document.getElementById("security-state"), "Checking", "info");
    try {
      const result = await getBridge().scan_device_ports(ip);
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The port check could not start.");
      }
    } catch (error) {
      pendingPortScan = null;
      inspectorPendingPortIp = "";
      setPill(document.getElementById("security-state"), "Check failed", "bad");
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
    document.body.classList.toggle("is-scanning", running);
    const statusbarIdle = document.getElementById("statusbar-idle");
    if (statusbarIdle) statusbarIdle.hidden = running;
    document.getElementById("scan-progress").hidden = !running;
    document.getElementById("cancel-scan-button").hidden = !running;
    document.getElementById("scan-button").disabled = running;
    document.querySelectorAll("[data-skeleton]").forEach((element) => { element.hidden = !running; });
    if (running) {
      setConnectionStatus("Scanning local network", "info");
      setText("scan-progress-label", "Getting ready…");
      document.getElementById("scan-progress-track").setAttribute("aria-valuenow", "0");
      document.getElementById("scan-progress-value").style.width = "0%";
    }
  }

  function handleScanProgress(progress) {
    const total = number(progress.total) || 0;
    const completed = number(progress.completed) || 0;
    const percent = total ? clamp(completed / total * 100, 0, 100) : 0;
    document.getElementById("scan-progress-track").setAttribute("aria-valuenow", String(Math.round(percent)));
    document.getElementById("scan-progress-value").style.width = `${percent}%`;
    setText("scan-progress-label", `${completed} / ${total} hosts · ${number(progress.active) || 0} responding`);
  }

  function handleScanComplete(payload) {
    setScanRunning(false);
    if (payload.latest_scan) {
      latestScan = payload.latest_scan;
      devices = Array.isArray(latestScan.devices) ? latestScan.devices.slice() : [];
      if (Array.isArray(payload.history) && payload.history.length) {
        scanHistory = payload.history.slice();
      } else {
        const key = latestScan.scan_id ?? latestScan.id;
        scanHistory = [
          latestScan,
          ...scanHistory.filter((item) => (item.scan_id ?? item.id) !== key),
        ].slice(0, 20);
      }
      actionPlan = payload.action_plan || {};
      if (payload.nicknames) nicknames = payload.nicknames;
      if (Array.isArray(payload.insights)) insights = payload.insights;
      if (payload.radar_details && typeof payload.radar_details === "object") {
        radarDetails = payload.radar_details;
      }
      if (payload.network_info && typeof payload.network_info === "object") {
        networkInfo = payload.network_info;
      }
      const score = actionPlan.health && actionPlan.health.score || latestScan.health_score;
      const id = payload.scan_id || latestScan.scan_id;
      if (score !== undefined && !trendPoints.some((item) => item.scan_id === id)) {
        trendPoints.push({ scan_id: id, timestamp: latestScan.timestamp || latestScan.started_at, score });
      }
      renderAll(payload.radar_axes || {});
    }
    const cancelled = Boolean(payload.cancelled);
    setConnectionStatus(cancelled ? "Scan stopped" : "Scan complete", cancelled ? "warn" : "ok");
    const foundCount = `${devices.length} ${pluralize(devices.length, "device")} found`;
    setText("scan-progress-label", cancelled ? `Scan stopped · ${foundCount}` : foundCount);
  }

  async function runTroubleshoot() {
    const button = document.getElementById("troubleshoot-button");
    const card = document.getElementById("troubleshoot-card");
    if (card && typeof card.scrollIntoView === "function") {
      card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    button.disabled = true;
    setResultPanel("Checking your adapter, router, and internet connection…", []);
    try {
      document.querySelectorAll(".troubleshoot-step").forEach((step) => {
        step.classList.remove("is-complete", "is-failed", "is-limited");
        setPill(step.querySelector(".status-pill"), "Checking", "info");
        setText(`troubleshoot-latency-${step.dataset.hop}`, "— ms");
      });
      const result = await getBridge().run_troubleshoot();
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The connection check could not start.");
      }
    } catch (error) {
      button.disabled = false;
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
      const step = document.querySelector(`.troubleshoot-step[data-hop="${name}"]`);
      const state = states[name];
      const style = statusStyle(state.label);
      setPill(step && step.querySelector(".status-pill"), state.label, style.tone);
      setText(`troubleshoot-latency-${name}`, state.latency === null ? "— ms" : `${formatNumber(state.latency)} ms`);
      if (step) {
        step.classList.toggle("is-complete", state.label === "Ready");
        step.classList.toggle("is-failed", state.label === "Not ready");
        step.classList.toggle("is-limited", state.label === "Limited");
      }
    });
    setResultPanel(result.explanation || "Connection check complete.", result.recommended_actions || [], result.verdict_title);
    document.getElementById("troubleshoot-button").disabled = false;
  }

  function setResultPanel(message, actions, title) {
    const panel = document.getElementById("troubleshoot-result");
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
      avgCell.textContent = entry.avg === null ? "—" : `${formatNumber(entry.avg)} ms`;
      const maxCell = document.createElement("td");
      maxCell.textContent = entry.max === null ? "—" : `${formatNumber(entry.max)} ms`;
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

    setText("live-average", formatNumber(avgVal));
    setText("live-maximum", formatNumber(maxVal));
    setText("live-minimum", formatNumber(minVal));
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

  async function exportReport(format) {
    const status = document.getElementById("export-status");
    status.textContent = `Preparing ${format.toUpperCase()} report…`;
    try {
      const result = await getBridge()[format === "pdf" ? "export_pdf" : "export_html"]();
      if (result.status === "saved") {
        status.textContent = `${format.toUpperCase()} report saved to ${result.path}`;
        setPill(document.getElementById("report-state"), "Report saved", "ok");
      } else if (result.status === "cancelled") {
        status.textContent = "Report export cancelled.";
        setPill(document.getElementById("report-state"), "Export cancelled", "neutral");
      } else {
        throw new Error(result.message || "The report could not be saved.");
      }
    } catch (error) {
      status.textContent = error.message || "The report could not be saved.";
      setPill(document.getElementById("report-state"), "Export failed", "bad");
    }
  }

  async function copySupportSummary() {
    const status = document.getElementById("export-status");
    const feedback = document.getElementById("copy-summary-feedback");
    const reportState = document.getElementById("report-state");
    status.textContent = "Preparing support summary…";
    try {
      const result = await getBridge().copy_support_summary();
      if (!result || result.status !== "copied") throw new Error(result && result.message || "The summary could not be copied.");
      status.textContent = "✓ Copied support summary to the clipboard.";
      setPill(reportState, "✓ Copied", "ok");
      if (feedback) {
        feedback.hidden = false;
        if (copyFeedbackTimer) clearTimeout(copyFeedbackTimer);
        copyFeedbackTimer = setTimeout(() => {
          feedback.hidden = true;
          setPill(reportState, latestScan ? "Ready to export" : "No report yet", latestScan ? "ok" : "neutral");
        }, 2000);
      }
    } catch (error) {
      if (feedback) feedback.hidden = true;
      status.textContent = error.message || "The summary could not be copied.";
      setPill(reportState, "Copy failed", "bad");
    }
  }

  function updateAlert() {
    const alert = document.getElementById("network-alert");
    const latency = devices.map((device) => number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms)).filter((v) => v !== null);
    const loss = devices.map((device) => number(device.packet_loss_pct ?? device.packet_loss)).filter((v) => v !== null);
    const maxLatency = latency.length ? Math.max(...latency) : 0;
    const maxLoss = loss.length ? Math.max(...loss) : 0;
    if (!latestScan || (maxLatency < 80 && maxLoss < 5)) {
      alert.hidden = true;
      return;
    }
    alert.hidden = false;
    if (maxLoss >= 5) {
      setText("network-alert-title", "Packet loss detected");
      setText("network-alert-message", `Some network checks did not get a response. Loss reached ${formatNumber(maxLoss)}%.`);
    } else {
      setText("network-alert-title", "Some devices are responding slowly");
      setText("network-alert-message", `The slowest average response was ${formatNumber(maxLatency)} ms. Calls and games may lag.`);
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
    renderActions();
    renderDevices();
    renderReports();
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
        if (!select.value && select.options.length > 1) select.selectedIndex = 1;
        if (!select.value) select.focus();
        startPortScan(select.value);
      }
    });
    document.getElementById("cancel-scan-button").addEventListener("click", cancelScan);
    document.getElementById("download-report-button").addEventListener("click", () => exportReport("pdf"));
    document.getElementById("export-pdf-button").addEventListener("click", () => exportReport("pdf"));
    document.getElementById("export-html-button").addEventListener("click", () => exportReport("html"));
    document.getElementById("copy-summary-button").addEventListener("click", copySupportSummary);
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
    document.getElementById("troubleshoot-button").addEventListener("click", runTroubleshoot);
    document.getElementById("security-check-button").addEventListener("click", () => startPortScan(document.getElementById("security-device").value));
    document.getElementById("security-device").addEventListener("change", renderSecurity);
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
      document.getElementById("troubleshoot-button").disabled = false;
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
      if (pendingPortScan && ip && pendingPortScan !== ip) return;
      pendingPortScan = null;
      securityResults.set(ip, normalizePorts(result.open_ports));
      renderSecurity();
      const activeInspected = inspectedDevice();
      if (activeInspected) renderDeviceInspector(activeInspected);
    });
    window.addEventListener("blip:port-scan-error", (event) => {
      inspectorPendingPortIp = "";
      pendingPortScan = null;
      setPill(document.getElementById("security-state"), "Check failed", "bad");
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