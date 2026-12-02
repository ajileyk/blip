(() => {
  "use strict";

  const RING_CIRCUMFERENCE = 326.73;
  const TYPICAL_SCORE = 80;
  const AXES = [
    { key: "speed", label: "Speed" },
    { key: "stability", label: "Stability" },
    { key: "packet_loss", label: "Packet Loss" },
    { key: "device_health", label: "Device Health" },
    { key: "security", label: "Security" },
  ];
  const READINESS = [
    { key: "video_calls", label: "Video calls" },
    { key: "online_gaming", label: "Online gaming" },
    { key: "hd_streaming", label: "HD streaming" },
    { key: "web_browsing", label: "Web browsing" },
  ];
  const PORT_DETAILS = {
    21: { service: "FTP", risk: "High", icon: "x-circle" },
    22: { service: "SSH", risk: "Medium", icon: "alert-triangle" },
    23: { service: "Telnet", risk: "High", icon: "x-circle" },
    25: { service: "SMTP", risk: "Medium", icon: "alert-triangle" },
    53: { service: "DNS", risk: "Info", icon: "help-circle" },
    80: { service: "HTTP", risk: "Medium", icon: "alert-triangle" },
    135: { service: "Microsoft RPC", risk: "Medium", icon: "alert-triangle" },
    139: { service: "NetBIOS", risk: "Medium", icon: "alert-triangle" },
    443: { service: "HTTPS", risk: "Info", icon: "help-circle" },
    445: { service: "SMB", risk: "High", icon: "x-circle" },
    3306: { service: "MySQL", risk: "High", icon: "x-circle" },
    3389: { service: "Remote Desktop", risk: "High", icon: "x-circle" },
    5900: { service: "VNC", risk: "High", icon: "x-circle" },
    8080: { service: "Alternate HTTP", risk: "Medium", icon: "alert-triangle" },
  };
  const ICONS = {
    router: '<path d="m5 10-2-5m16 5 2-5"></path><rect x="3" y="10" width="18" height="10" rx="2"></rect><path d="M7 15h.01M11 15h.01M15 15h.01"></path>',
    laptop: '<rect x="5" y="4" width="14" height="12" rx="1.5"></rect><path d="M3 20h18l-2-4H5z"></path>',
    phone: '<rect x="7" y="2.5" width="10" height="19" rx="2"></rect><path d="M11 18.5h2"></path>',
    tv: '<rect x="3" y="5" width="18" height="13" rx="2"></rect><path d="m8 22 4-4 4 4"></path>',
    iot: '<rect x="5" y="5" width="14" height="14" rx="3"></rect><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"></path><circle cx="12" cy="12" r="2"></circle>',
    devices: '<rect x="3" y="4" width="13" height="12" rx="2"></rect><path d="M7 20h5m-2.5-4v4"></path><rect x="17" y="8" width="4" height="12" rx="1.5"></rect>',
    "check-circle": '<circle cx="12" cy="12" r="9"></circle><path d="m8 12 2.5 2.5L16 9"></path>',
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

  let api = null;
  let initialized = false;
  let latestScan = null;
  let devices = [];
  let actionPlan = {};
  let trendPoints = [];
  let nicknames = {};
  let sharedCopy = {};
  let insights = [];
  let pendingNicknameDevice = null;
  let pendingPortScan = null;
  const securityResults = new Map();

  function icon(name, className = "icon") {
    return `<svg class="${className}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.devices}</svg>`;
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

  function setPill(element, label, tone, glyph) {
    if (!element) return;
    element.className = `status-pill status-${tone || "neutral"}`;
    const mark = document.createElement("span");
    mark.className = "status-glyph";
    mark.setAttribute("aria-hidden", "true");
    mark.textContent = glyph || "○";
    const text = document.createElement("span");
    text.textContent = label;
    element.replaceChildren(mark, text);
  }

  function statusStyle(status) {
    const value = String(status || "").toLowerCase();
    if (["healthy", "ready", "connected", "saved", "copied", "all clear", "excellent", "good"].includes(value)) {
      return { tone: "ok", glyph: "✓" };
    }
    if (["slow", "limited", "warning", "checking", "fair", "review findings"].includes(value)) {
      return { tone: "warn", glyph: "!" };
    }
    if (["unreachable", "not ready", "failed", "error", "needs attention"].includes(value)) {
      return { tone: "bad", glyph: "×" };
    }
    if (["info", "informational"].includes(value)) return { tone: "info", glyph: "i" };
    return { tone: "neutral", glyph: "○" };
  }

  function getBridge() {
    const bridge = window.pywebview && window.pywebview.api;
    if (!bridge) throw new Error("The local Python bridge is not available.");
    return bridge;
  }

  function setConnectionStatus(label, tone, glyph) {
    setPill(document.getElementById("connection-status"), label, tone, glyph);
  }

  function updateState(state) {
    if (!state || typeof state !== "object") throw new Error("BLIP returned an invalid initial state.");
    latestScan = state.latest_scan || null;
    devices = Array.isArray(latestScan && latestScan.devices) ? latestScan.devices.slice() : [];
    actionPlan = state.action_plan || {};
    trendPoints = Array.isArray(state.trend_points) ? state.trend_points.slice() : [];
    nicknames = state.nicknames && typeof state.nicknames === "object" ? state.nicknames : {};
    sharedCopy = state.copy && typeof state.copy === "object" ? state.copy : {};
    insights = Array.isArray(state.insights) ? state.insights : [];
    renderSharedCopy();
    renderAll(state.radar_axes || {});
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
      ["troubleshoot-button", buttons.check_connection],
      ["security-check-button", buttons.check_security],
    ].forEach(([id, label]) => {
      const target = document.getElementById(id);
      const span = target && target.querySelector("span");
      if (span && label) span.textContent = label;
    });
    if (sharedCopy.help_modal_title) setText("help-title", sharedCopy.help_modal_title);
    if (sharedCopy.help_modal_intro) setText("help-intro", sharedCopy.help_modal_intro);
    const items = Array.isArray(sharedCopy.help_items) ? sharedCopy.help_items : [];
    document.querySelectorAll("#help-modal .help-item").forEach((section, index) => {
      const item = items[index];
      if (!Array.isArray(item)) return;
      [section.querySelector("h3"), section.querySelector("p"), section.querySelector("span")]
        .forEach((node, itemIndex) => {
          if (node && item[itemIndex] !== undefined) node.textContent = String(item[itemIndex]);
        });
    });
  }

  function renderAll(radarAxes) {
    renderHeader();
    renderScore();
    renderReadiness();
    renderRadar(radarAxes);
    renderTrend();
    renderInsights();
    renderActions();
    renderDevices();
    populateDeviceSelect("live-watch-target", "Select a scanned device");
    populateDeviceSelect("security-device", "Choose a device");
    renderReports();
    renderSecurity();
    updateAlert();
  }

  function renderHeader() {
    setConnectionStatus("Bridge connected", "ok", "✓");
    const timestamp = latestScan && (latestScan.timestamp || latestScan.started_at);
    setText("last-scan", `Last scan: ${formatDate(timestamp)}`);
    setText("device-count", latestScan ? `${devices.length} ${devices.length === 1 ? "device" : "devices"} found` : "No scan yet");
    const scanState = document.getElementById("dashboard-scan-state");
    scanState.textContent = latestScan ? "Scan complete" : "No scan yet";
    const scanPill = scanState.parentElement;
    scanPill.className = `status-pill status-${latestScan ? "ok" : "neutral"}`;
    scanPill.querySelector(".status-glyph").textContent = latestScan ? "✓" : "○";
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
    if (score === null) {
      scoreElement.textContent = "—";
      ring.setAttribute("stroke-dashoffset", String(RING_CIRCUMFERENCE));
      setText("health-label", "Ready when you are");
      return;
    }
    const target = Math.round(clamp(score, 0, 100));
    const tone = target >= 85 ? "var(--ok-solid)" : target >= 70 ? "var(--warn-solid)" : "var(--bad-solid)";
    ring.setAttribute("stroke", tone);
    if (scoreBox) scoreBox.setAttribute("aria-label", `Network health score ${target} out of 100`);
    setText("health-label", actionPlan.health.label || scoreLabel(target));
    const pill = document.querySelector(".score-card .card-heading .status-pill");
    const style = statusStyle(scoreLabel(target));
    setPill(pill, actionPlan.health.label || scoreLabel(target), style.tone, style.glyph);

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
        setPill(tile.querySelector(".status-pill"), "Not checked", "neutral", "○");
      } else {
        const style = statusStyle(status);
        setPill(tile.querySelector(".status-pill"), status, style.tone, style.glyph);
      }
    });
  }

  function renderRadar(axes) {
    const target = document.getElementById("radar-chart");
    if (!latestScan) {
      target.innerHTML = `<span class="chart-placeholder-icon" aria-hidden="true">${icon("devices")}</span><p>Run a scan to see your five network health scores.</p>`;
      target.setAttribute("aria-label", "Radar chart will appear after a network scan");
      return;
    }
    const values = AXES.map((axis) => clamp(number(axes[axis.key]) || 0, 0, 100));
    const cx = 220;
    const cy = 164;
    const radius = 86;
    const angle = (index) => -Math.PI / 2 + index * Math.PI * 2 / AXES.length;
    const point = (index, value) => ({
      x: cx + Math.cos(angle(index)) * radius * value / 100,
      y: cy + Math.sin(angle(index)) * radius * value / 100,
    });
    const pointString = (points) => points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const grids = [20, 40, 60, 80, 100].map((level) =>
      `<polygon points="${pointString(AXES.map((_, index) => point(index, level)))}" fill="none" stroke="var(--border-strong)" stroke-width="1"></polygon>`
    ).join("");
    const spokes = AXES.map((_, index) => {
      const end = point(index, 100);
      return `<line x1="${cx}" y1="${cy}" x2="${end.x.toFixed(1)}" y2="${end.y.toFixed(1)}" stroke="var(--divider)"></line>`;
    }).join("");
    const labels = AXES.map((axis, index) => {
      const a = angle(index);
      const anchor = Math.abs(Math.cos(a)) < 0.25 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
      const pct = { x: cx + Math.cos(a) * 112, y: cy + Math.sin(a) * 112 };
      const name = { x: cx + Math.cos(a) * 145, y: cy + Math.sin(a) * 145 };
      const value = values[index];
      const color = value >= 80 ? "var(--ok-fg)" : value >= 50 ? "var(--warn-fg)" : "var(--bad-fg)";
      return `<text x="${pct.x.toFixed(1)}" y="${pct.y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle" fill="${color}" font-size="12" font-weight="700">${Math.round(value)}%</text><text x="${name.x.toFixed(1)}" y="${name.y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle" fill="var(--text-muted)" font-size="11">${escapeHtml(axis.label)}</text>`;
    }).join("");
    const vertices = values.map((value, index) => point(index, value));
    const dots = vertices.map((p) =>
      `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.5" fill="var(--primary)" stroke="var(--card)" stroke-width="1.5"></circle>`
    ).join("");
    target.innerHTML = `<svg viewBox="0 0 440 328" role="img" aria-labelledby="radar-title-svg radar-desc-svg" style="display:block;width:100%;max-height:300px;overflow:visible"><title id="radar-title-svg">Network Health Summary</title><desc id="radar-desc-svg">Five network scores from zero to one hundred.</desc>${grids}${spokes}<polygon points="${pointString(vertices)}" fill="var(--primary-soft)" stroke="var(--primary)" stroke-width="2.5" stroke-linejoin="round"></polygon>${dots}${labels}</svg>`;
      target.setAttribute("aria-label", "Five-axis network health radar chart");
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
    if (!points.length) {
      target.style.display = "grid";
      target.innerHTML = `<span class="chart-placeholder-icon" aria-hidden="true">${icon("clock")}</span><p>Your scan history will appear here.</p>`;
      setText("trend-comparison-label", "Typical home network: 80");
      return;
    }

    const comparison = points.length > 1 ? points[points.length - 2].score : TYPICAL_SCORE;
    const comparisonLabel = points.length > 1 ? "Previous scan" : "Typical home network";
    setText("trend-comparison-label", `${comparisonLabel}: ${Math.round(comparison)}`);
    const width = 640;
    const left = 44;
    const right = 618;
    const top = 20;
    const bottom = 190;
    const y = (value) => bottom - clamp(value, 0, 100) * (bottom - top) / 100;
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
    const grid = [0, 25, 50, 75, 100].map((value) =>
      `<line x1="${left}" y1="${y(value).toFixed(1)}" x2="${right}" y2="${y(value).toFixed(1)}" stroke="var(--divider)"></line><text x="8" y="${(y(value) + 4).toFixed(1)}" fill="var(--text-muted)" font-size="11">${value}</text>`
    ).join("");
    const dots = coords.map((item) => {
      const label = `${formatDate(item.timestamp)} · ${Math.round(item.score)} out of 100`;
      return `<circle cx="${item.x.toFixed(1)}" cy="${item.y.toFixed(1)}" r="4" fill="var(--primary)" stroke="var(--card)" stroke-width="2"><title>${escapeHtml(label)}</title></circle>`;
    }).join("");
    const endLabels = [coords[0], coords[coords.length - 1]].map((item, index) =>
      `<text x="${index ? right : left}" y="212" text-anchor="${index ? "end" : "start"}" fill="var(--text-muted)" font-size="11">${escapeHtml(item.timestamp ? formatDate(item.timestamp) : "Scan")}</text>`
    ).join("");
    target.style.display = "flex";
    target.innerHTML = `<svg viewBox="0 0 ${width} 220" role="img" aria-labelledby="trend-svg-title trend-svg-desc" style="display:block;width:100%;min-width:0;flex:1 1 350px"><title id="trend-svg-title">Health score trend</title><desc id="trend-svg-desc">Recent health scores compared with ${escapeHtml(comparisonLabel)} at ${Math.round(comparison)}.</desc><defs><linearGradient id="trend-score-gradient" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="var(--primary)" stop-opacity=".28"></stop><stop offset="100%" stop-color="var(--primary)" stop-opacity=".02"></stop></linearGradient></defs>${grid}<line x1="${left}" y1="${y(comparison).toFixed(1)}" x2="${right}" y2="${y(comparison).toFixed(1)}" stroke="var(--chart-secondary)" stroke-width="2" stroke-dasharray="6 5"></line><path d="${area}" fill="url(#trend-score-gradient)"></path><path d="${path}" fill="none" stroke="var(--primary)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>${dots}${endLabels}</svg><aside aria-label="Score comparison" style="display:grid;flex:0 1 142px;min-width:118px;align-content:center;gap:8px;text-align:left"><div style="padding:12px;border:1px solid var(--border);border-radius:8px;background:var(--card)"><span style="display:block;color:var(--text-muted);font-size:12px">Your Score</span><strong style="display:block;color:var(--primary);font-size:26px;line-height:1.2">${Math.round(current)}</strong><span style="color:var(--text-muted);font-size:12px">out of 100</span></div><div style="padding:12px;border:1px solid var(--border);border-radius:8px;background:var(--card)"><span style="display:block;color:var(--text-muted);font-size:12px">${escapeHtml(comparisonLabel)}</span><strong style="display:block;color:var(--text-secondary);font-size:26px;line-height:1.2">${Math.round(comparison)}</strong><span style="color:var(--text-muted);font-size:12px">out of 100</span></div></aside>`;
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
    if (!Array.isArray(insights) || !insights.length) return;
    list.replaceChildren();
    insights.slice(0, 5).forEach((message) => {
      const text = String(message);
      const lower = text.toLowerCase();
      const tone = /unreachable|did not respond|high-risk/.test(lower) ? "bad"
        : /loss|elevated|slow/.test(lower) ? "warn"
          : /healthy|no action|no connection/.test(lower) ? "ok" : "neutral";
      const row = document.createElement("li");
      row.className = `insight-row insight-${tone}`;
      const glyph = document.createElement("span");
      glyph.className = "insight-symbol";
      glyph.innerHTML = icon(tone === "bad" ? "x-circle" : tone === "warn" ? "alert-triangle" : tone === "ok" ? "check-circle" : "help-circle");
      const copy = document.createElement("span");
      copy.textContent = text;
      row.append(glyph, copy);
      list.append(row);
    });
  }

  function renderActions() {
    const container = document.getElementById("recommended-actions");
    const recommendations = actionPlan.recommendations;
    if (!Array.isArray(recommendations) || !recommendations.length) return;
    container.replaceChildren();
    const actions = recommendations.filter((item) => item && item.severity !== "Info").slice(0, 3);
    if (!actions.length) {
      const row = document.createElement("div");
      row.className = "insight-row insight-ok";
      row.innerHTML = `${icon("check-circle")}<span>You're all set. Nothing needs your attention right now.</span>`;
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

  function navigateToPage(name) {
    const target = document.querySelector(`[data-page="${name}"]`);
    if (!target) return;
    document.querySelectorAll("[data-page]").forEach((page) => { page.hidden = page !== target; });
    document.querySelectorAll(".nav-link[data-page-target]").forEach((button) => {
      const active = button.dataset.pageTarget === name;
      button.classList.toggle("is-active", active);
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    target.scrollIntoView({ block: "start" });
  }

  function renderDevices() {
    const body = document.getElementById("device-rows");
    const template = document.getElementById("device-row-template");
    const search = document.getElementById("device-search").value.trim().toLowerCase();
    const sortKey = document.getElementById("device-sort").value || "ip_address";
    const visible = devices.filter((device) =>
      [device.nickname, device.hostname, device.vendor, device.device_role, device.ip_address, device.mac_address]
        .join(" ").toLowerCase().includes(search)
    );
    visible.sort((a, b) => {
      const left = number(a[sortKey]);
      const right = number(b[sortKey]);
      if (left !== null && right !== null) return left - right;
      return String(a[sortKey] || "").localeCompare(String(b[sortKey] || ""), undefined, { numeric: true, sensitivity: "base" });
    });
    body.replaceChildren();
    if (!visible.length) {
      const row = document.createElement("tr");
      row.className = "empty-table-row";
      const cell = document.createElement("td");
      cell.colSpan = 8;
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.innerHTML = `<span class="empty-state-icon">${icon("devices")}</span>`;
      const heading = document.createElement("strong");
      heading.textContent = devices.length ? "No matching devices" : "No devices to show yet";
      const description = document.createElement("span");
      description.textContent = devices.length ? "Try a different search." : "Scan your local network to see connected devices and their response times.";
      empty.append(heading, description);
      cell.append(empty);
      row.append(cell);
      body.append(row);
      return;
    }
    visible.forEach((device) => {
      const row = template.content.firstElementChild.cloneNode(true);
      const ip = String(device.ip_address || "");
      const mac = String(device.mac_address || "");
      row.dataset.ip = ip;
      row.dataset.mac = mac;
      row.tabIndex = -1;
      const identity = row.querySelector(".device-identity");
      const badge = row.querySelector(".new-device-badge");
      identity.replaceChildren();
      const rawType = String(device.device_type || "").toLowerCase();
      const type = ["router", "laptop", "phone", "tv", "iot"].includes(rawType) ? rawType : "devices";
      const typeIcon = document.createElement("span");
      typeIcon.className = "device-type-icon";
      typeIcon.setAttribute("aria-hidden", "true");
      typeIcon.innerHTML = icon(type);
      const labels = document.createElement("span");
      labels.style.cssText = "display:grid;gap:2px;min-width:0";
      const name = document.createElement("button");
      name.type = "button";
      name.className = "device-name";
      name.style.cssText = "border:0;padding:0;background:transparent;color:var(--link);font:inherit;font-weight:650;text-align:left;cursor:pointer";
      name.textContent = String(device.nickname || device.hostname || ip || "Unknown device");
      name.setAttribute("aria-label", `Edit nickname for ${name.textContent}`);
      name.addEventListener("click", () => openNicknameEditor(device));
      const detail = document.createElement("span");
      detail.style.cssText = "color:var(--text-muted);font-size:12px";
      detail.textContent = String(device.vendor || device.device_role || type);
      labels.append(name, detail);
      badge.hidden = !device.is_new;
      identity.append(typeIcon, labels, badge);
      const cells = row.querySelectorAll("td");
      cells[1].textContent = ip || "—";
      cells[2].textContent = mac || "—";
      const average = number(device.avg_latency_ms ?? device.avg_latency ?? device.latency_ms);
      const maximum = number(device.max_latency_ms ?? device.max_latency);
      const loss = number(device.packet_loss_pct ?? device.packet_loss);
      const range = row.querySelector(".latency-range");
      const marker = row.querySelector(".latency-range-marker");
      const rangeLabel = row.querySelector(".latency-range-label");
      if (average === null) {
        marker.style.left = "0%";
        rangeLabel.textContent = "—";
        range.setAttribute("aria-label", "No latency measurement available");
      } else {
        marker.style.left = `${clamp(average / 250 * 100, 0, 100)}%`;
        rangeLabel.textContent = `${formatNumber(average)} ms`;
        range.setAttribute("aria-label", `Average latency ${formatNumber(average)} milliseconds; maximum ${formatNumber(maximum)} milliseconds`);
      }
      cells[4].textContent = average === null ? "—" : `${formatNumber(average)} ms`;
      cells[5].textContent = maximum === null ? "—" : `${formatNumber(maximum)} ms`;
      cells[6].textContent = loss === null ? "—" : `${formatNumber(loss)}%`;
      const status = String(device.status || (loss >= 100 ? "Unreachable" : "Healthy"));
      const style = statusStyle(status);
      setPill(cells[7].querySelector(".status-pill"), status, style.tone, style.glyph);
      body.append(row);
    });
  }

  function openNicknameEditor(device) {
    if (!device.mac_address || String(device.mac_address).toLowerCase() === "unknown") {
      showActionStatus("This device has no known MAC address, so it cannot be renamed.", "warn");
      return;
    }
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
    button.disabled = true;
    message.textContent = "Saving nickname…";
    try {
      const result = await getBridge().rename_device(String(pendingNicknameDevice.mac_address), nickname);
      if (!result || result.status !== "saved") throw new Error(result && result.message || "The nickname could not be saved.");
      nicknames = result.nicknames || nicknames;
      pendingNicknameDevice.nickname = nickname;
      document.getElementById("nickname-modal").close();
      renderDevices();
    } catch (error) {
      message.textContent = error.message || "The nickname could not be saved.";
    } finally {
      button.disabled = false;
    }
  }

  function populateDeviceSelect(id, placeholder) {
    const select = document.getElementById(id);
    const current = select.value;
    select.replaceChildren(new Option(placeholder, ""));
    devices.forEach((device) => {
      if (device.ip_address) {
        select.add(new Option(`${device.nickname || device.hostname || device.ip_address} · ${device.ip_address}`, device.ip_address));
      }
    });
    if (Array.from(select.options).some((option) => option.value === current)) select.value = current;
  }

  function renderReports() {
    const score = scoreValue();
    setText("report-health", score === null ? "— / 100" : `${Math.round(score)} / 100`);
    setText("report-device-count", latestScan ? String(devices.length) : "—");
    setText("report-last-scan", latestScan ? formatDate(latestScan.timestamp || latestScan.started_at) : "Not yet scanned");
    setText("report-subnet", latestScan && latestScan.subnet || "Not available");
    const state = document.getElementById("report-state");
    setPill(state, latestScan ? "Ready to export" : "No report yet", latestScan ? "ok" : "neutral", latestScan ? "✓" : "○");
  }

  function renderSecurity() {
    const list = document.getElementById("port-findings");
    const empty = document.getElementById("security-empty-state");
    const selected = document.getElementById("security-device").value;
    const saved = devices.filter((device) => Array.isArray(device.open_ports) && device.open_ports.length);
    let result = selected && securityResults.has(selected)
      ? { ip: selected, name: deviceName(selected), ports: securityResults.get(selected) }
      : saved.length
        ? { ip: saved[0].ip_address, name: saved[0].nickname || saved[0].hostname || saved[0].ip_address, ports: saved[0].open_ports }
        : null;
    if (!result) {
      list.hidden = true;
      empty.hidden = false;
      ["high-risk-count", "medium-risk-count", "info-risk-count"].forEach((id) => setText(id, "—"));
      setPill(document.getElementById("security-state"), "Not checked", "neutral", "○");
      return;
    }
    const details = normalizePorts(result.ports).map((port) => ({
      port,
      ...(PORT_DETAILS[port] || { service: "Unknown service", risk: "Info", icon: "help-circle" }),
    }));
    const high = details.filter((item) => item.risk === "High").length;
    const medium = details.filter((item) => item.risk === "Medium").length;
    const info = details.length - high - medium;
    setText("high-risk-count", String(high));
    setText("medium-risk-count", String(medium));
    setText("info-risk-count", String(info));
    setPill(document.getElementById("security-state"), high || medium ? "Review findings" : "All clear", high || medium ? "warn" : "ok", high || medium ? "!" : "✓");
    empty.hidden = true;
    list.hidden = false;
    list.replaceChildren();
    if (!details.length) {
      const clear = document.createElement("div");
      clear.className = "insight-row insight-ok";
      clear.innerHTML = `${icon("check-circle")}<span>No common open ports were found on ${escapeHtml(result.name)}.</span>`;
      list.append(clear);
      return;
    }
    details.sort((a, b) => riskRank(a.risk) - riskRank(b.risk) || a.port - b.port);
    details.forEach((item) => {
      const tone = item.risk === "High" ? "bad" : item.risk === "Medium" ? "warn" : "info";
      const row = document.createElement("article");
      row.className = `insight-row insight-${tone}`;
      const marker = document.createElement("span");
      marker.className = "insight-symbol";
      marker.innerHTML = icon(item.icon);
      const copy = document.createElement("span");
      copy.className = "action-copy";
      const heading = document.createElement("strong");
      heading.textContent = `${item.service} · Port ${item.port}`;
      const detail = document.createElement("span");
      detail.textContent = `${item.risk} risk on ${result.name}`;
      copy.append(heading, detail);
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
      setPill(document.getElementById("security-state"), "Choose a device", "warn", "!");
      return;
    }
    pendingPortScan = ip;
    setPill(document.getElementById("security-state"), "Checking", "info", "…");
    try {
      const result = await getBridge().scan_device_ports(ip);
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "The port check could not start.");
      }
    } catch (error) {
      pendingPortScan = null;
      setPill(document.getElementById("security-state"), "Check failed", "bad", "×");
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
      setConnectionStatus("Scan could not start", "bad", "×");
      showActionStatus(error.message, "bad");
    }
  }

  async function cancelScan() {
    try {
      const result = await getBridge().cancel_scan();
      if (result && result.status === "cancelling") setText("scan-progress-label", "Stopping scan…");
      if (result && result.status === "not_running") setScanRunning(false);
      if (result && result.status === "closed") throw new Error("The local BLIP window is closing.");
    } catch (error) {
      showActionStatus(error.message, "bad");
    }
  }

  function setScanRunning(running) {
    document.getElementById("scan-progress").hidden = !running;
    document.getElementById("cancel-scan-button").hidden = !running;
    document.getElementById("scan-button").disabled = running;
    document.querySelectorAll("[data-skeleton]").forEach((element) => { element.hidden = !running; });
    if (running) {
      setConnectionStatus("Scanning local network", "info", "…");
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
      actionPlan = payload.action_plan || {};
      if (payload.nicknames) nicknames = payload.nicknames;
      if (Array.isArray(payload.insights)) insights = payload.insights;
      const score = actionPlan.health && actionPlan.health.score || latestScan.health_score;
      const id = payload.scan_id || latestScan.scan_id;
      if (score !== undefined && !trendPoints.some((item) => item.scan_id === id)) {
        trendPoints.push({ scan_id: id, timestamp: latestScan.timestamp || latestScan.started_at, score });
      }
      renderAll(payload.radar_axes || {});
    }
    const cancelled = Boolean(payload.cancelled);
    setConnectionStatus(cancelled ? "Scan stopped" : "Scan complete", cancelled ? "warn" : "ok", cancelled ? "!" : "✓");
    setText("scan-progress-label", cancelled ? `Scan stopped · ${devices.length} devices found` : `${devices.length} ${devices.length === 1 ? "device" : "devices"} found`);
  }

  async function runTroubleshoot() {
    const button = document.getElementById("troubleshoot-button");
    button.disabled = true;
    setResultPanel("Checking your adapter, router, and internet connection…", []);
    document.querySelectorAll(".troubleshoot-step").forEach((step) => setPill(step.querySelector(".status-pill"), "Checking", "info", "…"));
    try {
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
    const statuses = {
      adapter: hops.adapter && hops.adapter.connected ? "Ready" : "Unreachable",
      gateway: hops.gateway && hops.gateway.reachable ? "Ready" : "Unreachable",
      internet: hops.internet && hops.internet.reachable
        ? hops.dns && !hops.dns.resolved ? "Limited" : "Ready"
        : "Unreachable",
    };
    Object.keys(statuses).forEach((name) => {
      const step = document.querySelector(`.troubleshoot-step[data-hop="${name}"]`);
      const style = statusStyle(statuses[name]);
      setPill(step && step.querySelector(".status-pill"), statuses[name], style.tone, style.glyph);
      if (step) {
        step.classList.toggle("is-complete", statuses[name] === "Ready");
        step.classList.toggle("is-failed", statuses[name] === "Unreachable");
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

  async function startLiveWatch() {
    const target = document.getElementById("live-watch-target").value;
    if (!target) {
      showActionStatus("Choose a scanned device before starting Live Watch.", "warn");
      return;
    }
    try {
      const result = await getBridge().start_live_watch(target);
      if (!result || !["started", "already_running"].includes(result.status)) {
        throw new Error(result && result.message || "Live Watch could not start.");
      }
      setLiveWatchState(true, result.target || target);
    } catch (error) {
      setPill(document.getElementById("live-watch-state"), "Not running", "bad", "×");
      showActionStatus(error.message, "bad");
    }
  }

  async function stopLiveWatch() {
    try {
      const result = await getBridge().stop_live_watch();
      if (result && result.status === "error") throw new Error(result.message || "Live Watch could not stop.");
      setLiveWatchState(false);
    } catch (error) {
      showActionStatus(error.message, "bad");
    }
  }

  function setLiveWatchState(running, target) {
    document.getElementById("live-watch-start").hidden = running;
    document.getElementById("live-watch-stop").hidden = !running;
    document.getElementById("live-watch-target").disabled = running;
    setPill(document.getElementById("live-watch-state"), running ? `Watching ${target}` : "Not running", running ? "ok" : "neutral", running ? "●" : "○");
  }

  function renderLiveTick(tick) {
    setText("live-average", formatNumber(tick.average_latency_ms));
    setText("live-maximum", formatNumber(tick.max_latency_ms));
    setText("live-loss", formatNumber(tick.packet_loss_pct));
    setPill(document.getElementById("live-watch-state"), `Watching ${tick.target || "local device"}`, "ok", "●");
    renderLiveChart(Array.isArray(tick.samples) ? tick.samples : [tick.sample]);
  }

  function renderLiveChart(samples) {
    const target = document.getElementById("live-chart");
    const values = samples.slice(-30).map(number);
    if (!values.length) return;
    const width = 600;
    const top = 18;
    const bottom = 148;
    const max = Math.max(50, ...values.filter((value) => value !== null)) * 1.2;
    const xAt = (index) => values.length <= 1 ? width / 2 : 18 + index * (width - 36) / (values.length - 1);
    const yAt = (value) => bottom - clamp(value / max, 0, 1) * (bottom - top);
    let paths = "";
    let path = "";
    values.forEach((value, index) => {
      if (value === null) {
        if (path) paths += `<path d="${path}" fill="none" stroke="var(--primary)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>`;
        path = "";
      } else {
        path += `${path ? " L" : "M"} ${xAt(index).toFixed(1)} ${yAt(value).toFixed(1)}`;
      }
    });
    if (path) paths += `<path d="${path}" fill="none" stroke="var(--primary)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"></path>`;
    const dots = values.map((value, index) => value === null
      ? `<circle cx="${xAt(index).toFixed(1)}" cy="${bottom}" r="3" fill="var(--bad-solid)"></circle>`
      : `<circle cx="${xAt(index).toFixed(1)}" cy="${yAt(value).toFixed(1)}" r="3.5" fill="var(--primary)" stroke="var(--card)" stroke-width="1.5"><title>${formatNumber(value)} ms</title></circle>`
    ).join("");
    const grid = [0, 0.5, 1].map((fraction) => {
      const y = top + fraction * (bottom - top);
      return `<line x1="18" y1="${y.toFixed(1)}" x2="${width - 18}" y2="${y.toFixed(1)}" stroke="var(--divider)"></line>`;
    }).join("");
    target.innerHTML = `<svg viewBox="0 0 ${width} 180" role="img" aria-labelledby="live-chart-title" style="display:block;width:100%;height:auto"><title id="live-chart-title">Recent Live Watch response times, up to 30 samples</title>${grid}${paths}${dots}<text x="18" y="170" fill="var(--text-muted)" font-size="11">Older</text><text x="${width - 18}" y="170" fill="var(--text-muted)" font-size="11" text-anchor="end">Latest</text></svg>`;
    target.setAttribute("aria-label", "Rolling chart of up to 30 local response-time samples");
  }

  async function exportReport(format) {
    const status = document.getElementById("export-status");
    status.textContent = `Preparing ${format.toUpperCase()} report…`;
    try {
      const result = await getBridge()[format === "pdf" ? "export_pdf" : "export_html"]();
      if (result.status === "saved") {
        status.textContent = `${format.toUpperCase()} report saved to ${result.path}`;
        setPill(document.getElementById("report-state"), "Report saved", "ok", "✓");
      } else if (result.status === "cancelled") {
        status.textContent = "Report export cancelled.";
        setPill(document.getElementById("report-state"), "Export cancelled", "neutral", "○");
      } else {
        throw new Error(result.message || "The report could not be saved.");
      }
    } catch (error) {
      status.textContent = error.message || "The report could not be saved.";
      setPill(document.getElementById("report-state"), "Export failed", "bad", "×");
    }
  }

  async function copySupportSummary() {
    const status = document.getElementById("export-status");
    status.textContent = "Preparing support summary…";
    try {
      const result = await getBridge().copy_support_summary();
      if (!result || result.status !== "copied") throw new Error(result && result.message || "The summary could not be copied.");
      status.textContent = "Support summary copied to the clipboard.";
      setPill(document.getElementById("report-state"), "Summary copied", "ok", "✓");
    } catch (error) {
      status.textContent = error.message || "The summary could not be copied.";
      setPill(document.getElementById("report-state"), "Copy failed", "bad", "×");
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

  function showActionStatus(message) {
    document.getElementById("network-alert").hidden = false;
    setText("network-alert-title", "BLIP update");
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
      setConnectionStatus("Bridge unavailable", "bad", "×");
      showActionStatus(error.message || "The local Python bridge could not be reached.");
    }
  }

  function setup() {
    document.getElementById("scan-button").addEventListener("click", startScan);
    document.getElementById("cancel-scan-button").addEventListener("click", cancelScan);
    document.getElementById("download-report-button").addEventListener("click", () => exportReport("pdf"));
    document.getElementById("export-pdf-button").addEventListener("click", () => exportReport("pdf"));
    document.getElementById("export-html-button").addEventListener("click", () => exportReport("html"));
    document.getElementById("copy-summary-button").addEventListener("click", copySupportSummary);
    document.getElementById("device-search").addEventListener("input", renderDevices);
    document.getElementById("device-sort").addEventListener("change", renderDevices);
    document.getElementById("live-watch-start").addEventListener("click", startLiveWatch);
    document.getElementById("live-watch-stop").addEventListener("click", stopLiveWatch);
    document.getElementById("troubleshoot-button").addEventListener("click", runTroubleshoot);
    document.getElementById("security-check-button").addEventListener("click", () => startPortScan(document.getElementById("security-device").value));
    document.getElementById("security-device").addEventListener("change", renderSecurity);
    document.getElementById("nickname-form").addEventListener("submit", saveNickname);
    document.querySelectorAll("[data-nickname-cancel]").forEach((button) => {
      button.addEventListener("click", () => document.getElementById("nickname-modal").close());
    });

    window.addEventListener("blip:scan-started", () => setScanRunning(true));
    window.addEventListener("blip:scan-progress", (event) => handleScanProgress(event.detail || {}));
    window.addEventListener("blip:scan-cancelling", () => setText("scan-progress-label", "Stopping scan…"));
    window.addEventListener("blip:scan-complete", (event) => handleScanComplete(event.detail || {}));
    window.addEventListener("blip:scan-error", (event) => {
      setScanRunning(false);
      setConnectionStatus("Scan failed", "bad", "×");
      showActionStatus(event.detail && event.detail.message || "The network scan failed.");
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
      if (pendingPortScan && ip && pendingPortScan !== ip) return;
      pendingPortScan = null;
      securityResults.set(ip, normalizePorts(result.open_ports));
      renderSecurity();
    });
    window.addEventListener("blip:port-scan-error", (event) => {
      pendingPortScan = null;
      setPill(document.getElementById("security-state"), "Check failed", "bad", "×");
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