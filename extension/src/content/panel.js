/**
 * Melting in-page panel UI.
 *
 * Renders the floating panel and mini-button using Shadow DOM
 * to isolate styles from the host page. Supports Save Job form
 * and Auto-Fill tabs with per-tab state management.
 */

import { extractJobData } from './capture/index.js';

// ============================================================================
// Module State
// ============================================================================

let meltingPanelRoot = null;
let meltingPanelState = null;
let meltingMiniBtnRoot = null;
let panelPosition = null; // {x, y} for dragged position
let urlWatcherInterval = null;
let lastWatchedUrl = null;

// ============================================================================
// SVG Assets
// ============================================================================

// Inline SVG for the M icon (no background, for panel header)
const MELTING_ICON_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 10 44 50" width="20" height="24">
  <defs>
    <linearGradient id="iceGradPanel" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:#a8e6ff"/>
      <stop offset="50%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2"/>
    </linearGradient>
    <linearGradient id="dripGradPanel" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2;stop-opacity:0.8"/>
    </linearGradient>
  </defs>
  <path d="M12 12 L12 42 L20 42 L20 24 L20 12 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M20 12 L32 28 L44 12 L44 20 L32 36 L20 20 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M44 12 L52 12 L52 42 L44 42 L44 24 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <ellipse cx="14" cy="44" rx="2" ry="3" fill="url(#dripGradPanel)"/>
  <path d="M14 47 Q14 54 14 52" stroke="url(#dripGradPanel)" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="32" cy="44" rx="2.5" ry="3" fill="url(#dripGradPanel)"/>
  <path d="M32 47 Q32 56 32 54" stroke="url(#dripGradPanel)" stroke-width="3.5" stroke-linecap="round"/>
  <ellipse cx="50" cy="44" rx="2" ry="2.5" fill="url(#dripGradPanel)"/>
</svg>`;

// Full logo SVG for mini button (with background)
const MELTING_LOGO_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="44" height="44">
  <defs>
    <linearGradient id="iceGradMini" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:#a8e6ff"/>
      <stop offset="50%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2"/>
    </linearGradient>
    <linearGradient id="highlightMini" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#ffffff;stop-opacity:0.6"/>
      <stop offset="100%" style="stop-color:#ffffff;stop-opacity:0"/>
    </linearGradient>
    <linearGradient id="dripGradMini" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2;stop-opacity:0.8"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="12" fill="#1a1a2e"/>
  <path d="M12 12 L12 42 L20 42 L20 24 L20 12 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M12 12 L16 14 L16 18 L12 16 Z" fill="url(#highlightMini)"/>
  <path d="M20 12 L32 28 L44 12 L44 20 L32 36 L20 20 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M26 16 L32 24 L32 28 L26 20 Z" fill="url(#highlightMini)"/>
  <path d="M44 12 L52 12 L52 42 L44 42 L44 24 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M44 12 L48 14 L48 18 L44 16 Z" fill="url(#highlightMini)"/>
  <line x1="14" y1="20" x2="18" y2="24" stroke="#ffffff" stroke-width="0.5" opacity="0.4"/>
  <line x1="46" y1="20" x2="50" y2="24" stroke="#ffffff" stroke-width="0.5" opacity="0.4"/>
  <ellipse cx="14" cy="44" rx="2" ry="3" fill="url(#dripGradMini)"/>
  <path d="M14 47 Q14 54 14 52" stroke="url(#dripGradMini)" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="14" cy="54" rx="2" ry="2.5" fill="url(#dripGradMini)"/>
  <ellipse cx="32" cy="44" rx="2.5" ry="3" fill="url(#dripGradMini)"/>
  <path d="M32 47 Q32 56 32 58" stroke="url(#dripGradMini)" stroke-width="3.5" stroke-linecap="round"/>
  <ellipse cx="50" cy="44" rx="2" ry="2.5" fill="url(#dripGradMini)"/>
  <path d="M50 46 Q50 50 50 48" stroke="url(#dripGradMini)" stroke-width="2.5" stroke-linecap="round"/>
</svg>`;

// ============================================================================
// Styles
// ============================================================================

function getPanelStyles() {
  return `
    .melting-panel {
      position: relative;
      width: 100%;
      background: linear-gradient(145deg, #1e1e32 0%, #1a1a2e 100%);
      color: #e0e0e0;
      border-radius: 12px;
      box-shadow: 0 8px 32px rgba(0,0,0,0.4), 0 0 0 1px rgba(255,255,255,0.05);
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      font-size: 14px;
      overflow: hidden;
      animation: melting-slide-in 0.25s ease-out;
      line-height: 1.4;
    }
    @keyframes melting-slide-in {
      from { transform: translateY(16px); opacity: 0; }
      to { transform: translateY(0); opacity: 1; }
    }
    .melting-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      background: linear-gradient(90deg, rgba(91,192,235,0.1) 0%, rgba(58,159,194,0.05) 100%);
      border-bottom: 1px solid rgba(255,255,255,0.06);
      cursor: grab;
      user-select: none;
    }
    .melting-header:active { cursor: grabbing; }
    .melting-header.dragging { cursor: grabbing; }
    .melting-logo {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 600;
      font-size: 13px;
      color: #e0e0e0;
    }
    .melting-logo svg { flex-shrink: 0; }
    .melting-close {
      background: none;
      border: none;
      color: #666;
      cursor: pointer;
      font-size: 18px;
      padding: 4px 6px;
      line-height: 1;
      border-radius: 6px;
      transition: all 0.15s;
    }
    .melting-close:hover { color: #fff; background: rgba(255,255,255,0.1); }
    .melting-body { padding: 14px; }
    .melting-job {
      font-weight: 600;
      font-size: 14px;
      margin-bottom: 4px;
      color: #f0f0f0;
    }
    .melting-company {
      font-size: 12px;
      color: #888;
      margin-bottom: 12px;
    }
    .melting-status {
      font-size: 12px;
      color: #5bc0eb;
      margin-bottom: 12px;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .melting-status.success { color: #4ade80; }
    .melting-status.error { color: #f87171; }
    .melting-actions { display: flex; gap: 8px; }
    .melting-btn {
      flex: 1;
      padding: 10px 14px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
      transition: all 0.15s;
      font-family: inherit;
    }
    .melting-btn:hover:not(:disabled) { transform: translateY(-1px); }
    .melting-btn:active:not(:disabled) { transform: translateY(0); }
    .melting-btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .melting-btn-primary {
      background: linear-gradient(135deg, #5bc0eb 0%, #3a9fc2 100%);
      color: #0f1419;
      box-shadow: 0 2px 8px rgba(91,192,235,0.3);
    }
    .melting-btn-primary:hover:not(:disabled) { box-shadow: 0 4px 12px rgba(91,192,235,0.4); }
    .melting-btn-success {
      background: linear-gradient(135deg, #4ade80 0%, #22c55e 100%);
      color: #0f1419;
      box-shadow: 0 2px 8px rgba(74,222,128,0.3);
    }
    .melting-btn-success:hover:not(:disabled) { box-shadow: 0 4px 12px rgba(74,222,128,0.4); }
    .melting-btn-ghost { background: rgba(255,255,255,0.08); color: #e0e0e0; }
    .melting-btn-ghost:hover:not(:disabled) { background: rgba(255,255,255,0.12); }
    .melting-spinner {
      display: inline-block;
      width: 12px;
      height: 12px;
      border: 2px solid rgba(91,192,235,0.2);
      border-top-color: #5bc0eb;
      border-radius: 50%;
      animation: melting-spin 0.7s linear infinite;
    }
    @keyframes melting-spin { to { transform: rotate(360deg); } }
    .melting-form-group { margin-bottom: 10px; }
    .melting-label {
      display: block;
      font-size: 11px;
      color: #888;
      margin-bottom: 4px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .melting-input {
      width: 100%;
      padding: 8px 10px;
      background: rgba(255,255,255,0.06);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 6px;
      color: #e0e0e0;
      font-size: 13px;
      font-family: inherit;
      outline: none;
      transition: border-color 0.15s;
      box-sizing: border-box;
    }
    .melting-input:focus { border-color: rgba(91,192,235,0.4); }
    .melting-input:disabled { opacity: 0.5; }
    .melting-url {
      font-size: 11px;
      color: #666;
      margin-bottom: 12px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .melting-link {
      color: #5bc0eb;
      text-decoration: none;
      font-size: 12px;
    }
    .melting-link:hover { text-decoration: underline; }
    .melting-not-connected {
      text-align: center;
      padding: 8px 0;
      color: #888;
      font-size: 13px;
      line-height: 1.6;
    }
    .melting-tabs {
      display: flex;
      border-bottom: 1px solid rgba(255,255,255,0.06);
    }
    .melting-tab {
      flex: 1;
      padding: 8px 12px;
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      color: #888;
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      font-family: inherit;
      transition: all 0.15s;
    }
    .melting-tab:hover { color: #e0e0e0; }
    .melting-tab.active {
      color: #5bc0eb;
      border-bottom-color: #5bc0eb;
    }
  `;
}

function getMiniBtnStyles() {
  return `
    .melting-mini-btn {
      cursor: pointer;
      border: none;
      background: none;
      padding: 0;
      display: block;
      border-radius: 12px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.4), 0 0 0 1px rgba(255,255,255,0.05);
      transition: all 0.2s ease;
      animation: melting-pop-in 0.2s ease-out;
    }
    .melting-mini-btn:hover {
      transform: scale(1.08);
      box-shadow: 0 6px 24px rgba(0,0,0,0.5), 0 0 0 1px rgba(91,192,235,0.2);
    }
    .melting-mini-btn:active { transform: scale(0.95); }
    @keyframes melting-pop-in {
      from { transform: scale(0.5); opacity: 0; }
      to { transform: scale(1); opacity: 1; }
    }
  `;
}

// ============================================================================
// Helpers
// ============================================================================

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function getJobUrl(jobId, pageUrl) {
  const isLocal = pageUrl && pageUrl.includes("localhost");
  const base = isLocal ? "http://localhost:5174" : "https://melting.live";
  return `${base}/jobs/${jobId}`;
}

/**
 * Capture current input values from the DOM before re-rendering.
 * Prevents loss of user edits when panel_init response triggers re-render.
 */
function captureInputValues() {
  if (!meltingPanelRoot || !meltingPanelState) return;
  if (meltingPanelState.activeTab !== "save_job") return;
  const sj = meltingPanelState.saveJob;
  if (sj.mode !== "form" && sj.mode !== "saving") return;

  const { panel } = meltingPanelRoot;
  const titleInput = panel.querySelector('[data-field="title"]');
  const companyInput = panel.querySelector('[data-field="company"]');
  if (titleInput) sj.title = titleInput.value;
  if (companyInput) sj.company = companyInput.value;
}

// ============================================================================
// Panel State Management
// ============================================================================

/**
 * Show or update the panel with per-tab shallow merge semantics.
 *
 * Accepts partial state. The `saveJob` and `autoFill` sub-objects are merged
 * independently so callers can update one tab without losing the other.
 *
 * Also handles backward-compatible flat state from `show_melting_panel` messages
 * (auto-fill flow from background): { mode, job_id, job_title, company_name }.
 */
function showMeltingPanel(data) {
  // Only show panel in the top frame, not iframes
  if (window !== window.top) return;

  // Hide mini button if visible
  hideMiniButton();

  // Convert old flat state to new per-tab structure
  if (data.mode && !data.saveJob && !data.autoFill) {
    data = {
      activeTab: "auto_fill",
      autoFill: {
        mode: data.mode,
        jobId: data.job_id,
        jobTitle: data.job_title,
        companyName: data.company_name,
        error: data.error,
      },
    };
  }

  // Capture user's input values before re-rendering
  captureInputValues();

  if (!meltingPanelRoot) {
    const host = document.createElement("div");
    host.id = "melting-ext-panel";

    // Load saved position or use default (bottom-right)
    chrome.storage.local.get(["meltingPanelPosition"], (result) => {
      if (result.meltingPanelPosition) {
        panelPosition = result.meltingPanelPosition;
        applyPanelPosition(host);
      }
    });

    // Default position (bottom-right) - will be overwritten if saved position exists
    host.style.cssText = `
      position: fixed !important;
      bottom: 20px !important;
      right: 20px !important;
      z-index: 2147483647 !important;
      width: 280px !important;
      height: auto !important;
      display: block !important;
      visibility: visible !important;
      opacity: 1 !important;
      pointer-events: auto !important;
      transform: none !important;
      clip: auto !important;
      overflow: visible !important;
    `;

    const shadow = host.attachShadow({ mode: "closed" });

    const style = document.createElement("style");
    style.textContent = getPanelStyles();

    const panel = document.createElement("div");
    panel.className = "melting-panel";

    shadow.appendChild(style);
    shadow.appendChild(panel);
    document.body.appendChild(host);

    meltingPanelRoot = { host, shadow, panel };

    // Set up dragging
    setupPanelDrag(shadow, host);

    // Watch for SPA URL changes while panel is open
    startUrlWatcher();
  }

  // Initialize default state if first call
  if (!meltingPanelState) {
    meltingPanelState = {
      connected: null,
      activeTab: "save_job",
      hasDraft: false,
      saveJob: { mode: "extracting" },
      autoFill: { mode: null },
    };
  }

  // Shallow merge per tab
  if (data.saveJob) {
    meltingPanelState.saveJob = { ...meltingPanelState.saveJob, ...data.saveJob };
  }
  if (data.autoFill) {
    meltingPanelState.autoFill = { ...meltingPanelState.autoFill, ...data.autoFill };
  }

  // Merge top-level fields
  if (data.connected !== undefined) meltingPanelState.connected = data.connected;
  if (data.activeTab !== undefined) meltingPanelState.activeTab = data.activeTab;
  if (data.hasDraft !== undefined) meltingPanelState.hasDraft = data.hasDraft;

  renderMeltingPanel();
}

// ============================================================================
// Panel Rendering
// ============================================================================

// SECURITY: All user-supplied strings (titles, company names, error messages)
// MUST be passed through escapeHtml() before insertion into innerHTML.
function renderMeltingPanel() {
  if (!meltingPanelRoot || !meltingPanelState) return;

  const { panel } = meltingPanelRoot;
  const state = meltingPanelState;

  let bodyHtml = "";

  if (state.activeTab === "save_job") {
    bodyHtml = renderSaveJobTab(state);
  } else if (state.activeTab === "auto_fill") {
    bodyHtml = renderAutoFillTab(state);
  }

  // Tab bar (only when both tabs available)
  let tabsHtml = '';
  if (state.hasDraft) {
    const sjActive = state.activeTab === 'save_job' ? ' active' : '';
    const afActive = state.activeTab === 'auto_fill' ? ' active' : '';
    tabsHtml = '<div class="melting-tabs">' +
      '<button class="melting-tab' + sjActive + '" data-action="switch-tab" data-tab="save_job">Save Job</button>' +
      '<button class="melting-tab' + afActive + '" data-action="switch-tab" data-tab="auto_fill">Auto-Fill</button>' +
      '</div>';
  }

  panel.innerHTML =
    '<div class="melting-header">' +
    '<div class="melting-logo">' + MELTING_ICON_SVG + '<span>Melting</span></div>' +
    '<button class="melting-close" data-action="close">&times;</button>' +
    '</div>' +
    tabsHtml +
    '<div class="melting-body">' +
    bodyHtml +
    '</div>';

  // Wire up action handlers
  panel.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", handlePanelAction);
  });
}

function renderSaveJobTab(state) {
  const sj = state.saveJob;

  // Not connected (only after panel_init response confirms disconnected)
  if (state.connected === false) {
    return '<div class="melting-not-connected">' +
      'Not connected to Melting.<br>' +
      '<span style="font-size:11px;color:#666">Log in at melting.live and try again.</span>' +
      '</div>';
  }

  // Success
  if (sj.mode === "success") {
    const link = getJobUrl(sj.jobId, sj.url);
    return '<div class="melting-status success">Saved!</div>' +
      '<a class="melting-link" href="' + escapeHtml(link) + '" target="_blank">View in Melting &rarr;</a>';
  }

  // Duplicate
  if (sj.mode === "duplicate") {
    const link = getJobUrl(sj.jobId, sj.url);
    return '<div class="melting-status">Already saved</div>' +
      '<a class="melting-link" href="' + escapeHtml(link) + '" target="_blank">View in Melting &rarr;</a>';
  }

  // Error (with retry — returns to form with inputs preserved)
  if (sj.mode === "error") {
    return '<div class="melting-status error">' + escapeHtml(sj.error || "Something went wrong") + '</div>' +
      '<div class="melting-actions">' +
      '<button class="melting-btn melting-btn-ghost" data-action="save-job-retry">Try Again</button>' +
      '</div>';
  }

  // Extracting (brief loading state)
  if (sj.mode === "extracting") {
    return '<div class="melting-status"><span class="melting-spinner"></span> Loading...</div>';
  }

  // Form (mode === "form" or "saving")
  const disabled = sj.mode === "saving" ? "disabled" : "";
  const btnText = sj.mode === "saving" ? "Saving..." : "Save to Melting";

  return '<div class="melting-form-group">' +
    '<label class="melting-label">Job Title</label>' +
    '<input class="melting-input" data-field="title" value="' + escapeHtml(sj.title || "") + '" ' + disabled + ' placeholder="e.g. Software Engineer"/>' +
    '</div>' +
    '<div class="melting-form-group">' +
    '<label class="melting-label">Company</label>' +
    '<input class="melting-input" data-field="company" value="' + escapeHtml(sj.company || "") + '" ' + disabled + ' placeholder="e.g. Acme Inc"/>' +
    '</div>' +
    '<div class="melting-url">' + escapeHtml(sj.url || "") + '</div>' +
    '<div class="melting-actions">' +
    '<button class="melting-btn melting-btn-primary" data-action="capture-save" ' + disabled + '>' + btnText + '</button>' +
    '</div>';
}

function renderAutoFillTab(state) {
  const af = state.autoFill;
  if (!af || !af.mode) return "";

  let statusHtml = "";
  let actionsHtml = "";
  let statusClass = "";

  switch (af.mode) {
    case "draft_found":
      statusHtml = "Draft ready to auto-fill";
      actionsHtml =
        '<button class="melting-btn melting-btn-primary" data-action="auto-fill">Auto-Fill</button>';
      break;

    case "filling":
      statusHtml = '<span class="melting-spinner"></span>Filling form...';
      break;

    case "filled":
      statusHtml = "Form filled successfully";
      statusClass = "success";
      break;

    case "marking":
      statusHtml = "Form filled successfully";
      statusClass = "success";
      actionsHtml =
        '<button class="melting-btn melting-btn-success" disabled>Marking...</button>';
      break;

    case "applied":
      statusHtml = "Marked as applied!";
      statusClass = "success";
      break;

    case "error":
      statusHtml = escapeHtml(af.error || "Something went wrong");
      statusClass = "error";
      actionsHtml =
        '<button class="melting-btn melting-btn-ghost" data-action="auto-fill">Retry</button>';
      break;
  }

  // Always show "Mark as Applied" when we have a jobId (unless already marking/applied)
  if (af.jobId && af.mode !== "marking" && af.mode !== "applied") {
    actionsHtml +=
      '<button class="melting-btn melting-btn-success" data-action="mark-applied">Mark as Applied</button>';
  }

  return (af.jobTitle
      ? '<div class="melting-job">' + escapeHtml(af.jobTitle) + '</div>'
      : '') +
    (af.companyName
      ? '<div class="melting-company">' + escapeHtml(af.companyName) + '</div>'
      : '') +
    '<div class="melting-status' + (statusClass ? ' ' + statusClass : '') + '">' +
    statusHtml +
    '</div>' +
    '<div class="melting-actions">' +
    actionsHtml +
    '</div>';
}

// ============================================================================
// Panel Actions
// ============================================================================

function handlePanelAction(e) {
  const action = e.target.closest("[data-action]")?.dataset.action;
  if (!action) return;

  switch (action) {
    case "close":
      hideMeltingPanel();
      break;

    case "switch-tab": {
      const tab = e.target.closest("[data-tab]")?.dataset.tab;
      if (tab) {
        // If switching to Save Job and extraction never ran (auto-draft-check path),
        // run extraction now so the form gets populated instead of spinning forever.
        if (tab === "save_job" && meltingPanelState?.saveJob?.mode === "extracting") {
          const extracted = extractJobData();
          const url = window.location.href;
          let provider = "";
          try { provider = new URL(url).hostname; } catch { /* ignore */ }
          showMeltingPanel({
            activeTab: tab,
            saveJob: {
              mode: "form",
              title: extracted.title || "",
              company: extracted.company || "",
              companyDomain: extracted.company_domain || null,
              url,
              provider,
              tier: extracted.tier,
            },
          });
        } else {
          showMeltingPanel({ activeTab: tab });
        }
      }
      break;
    }

    case "capture-save":
      handleCaptureSave();
      break;

    case "save-job-retry":
      // Go back to form with preserved inputs
      showMeltingPanel({ saveJob: { mode: "form" } });
      break;

    case "auto-fill":
      showMeltingPanel({ autoFill: { mode: "filling" } });
      chrome.runtime.sendMessage(
        { type: "check_and_fill_draft", url: window.location.href },
        (result) => {
          if (chrome.runtime.lastError) {
            showMeltingPanel({ autoFill: { mode: "error", error: "Extension disconnected" } });
            return;
          }
          if (result?.success) {
            showMeltingPanel({
              autoFill: {
                mode: "filled",
                jobId: result.job_id,
                jobTitle: result.job_title || meltingPanelState?.autoFill?.jobTitle,
                companyName: result.company_name || meltingPanelState?.autoFill?.companyName,
              },
            });
          } else {
            showMeltingPanel({
              autoFill: {
                mode: "error",
                error: result?.no_draft
                  ? "No saved draft found for this page"
                  : result?.error || "Failed to fill form",
              },
            });
          }
        }
      );
      break;

    case "mark-applied":
      if (meltingPanelState?.autoFill?.jobId) {
        showMeltingPanel({ autoFill: { mode: "marking" } });
        chrome.runtime.sendMessage(
          { type: "mark_as_applied", job_id: meltingPanelState.autoFill.jobId },
          (result) => {
            if (chrome.runtime.lastError || !result?.success) {
              showMeltingPanel({ autoFill: { mode: "filled" } });
              return;
            }
            showMeltingPanel({ autoFill: { mode: "applied" } });
            // Clear state and hide without mini button - task is complete
            setTimeout(() => {
              meltingPanelState = null;
              hideMeltingPanel(false);
            }, 2000);
          }
        );
      }
      break;
  }
}

/**
 * Handle Save button click in the Save Job form.
 * Reads input values from DOM, validates, sends capture_submit to background.
 */
function handleCaptureSave() {
  const panel = meltingPanelRoot?.panel;
  if (!panel) return;

  // Read current input values from DOM
  const titleInput = panel.querySelector('[data-field="title"]');
  const companyInput = panel.querySelector('[data-field="company"]');
  const title = titleInput?.value?.trim() || "";
  const company = companyInput?.value?.trim() || "";

  if (!title || !company) {
    showMeltingPanel({ saveJob: { mode: "error", error: "Job title and company are required." } });
    return;
  }

  // Update state with current values and set saving mode
  showMeltingPanel({ saveJob: { mode: "saving", title, company } });

  const sj = meltingPanelState.saveJob;
  chrome.runtime.sendMessage(
    {
      type: "capture_submit",
      title,
      company,
      company_domain: sj.companyDomain || null,
      url: sj.url,
      provider: sj.provider || "",
    },
    (response) => {
      if (chrome.runtime.lastError) {
        showMeltingPanel({ saveJob: { mode: "error", error: "Connection lost. Try again." } });
        return;
      }

      if (!response.success) {
        showMeltingPanel({ saveJob: { mode: "error", error: response.error } });
        return;
      }

      const result = response.data;
      if (result.status === "duplicate") {
        showMeltingPanel({ saveJob: { mode: "duplicate", jobId: result.job.id } });
      } else {
        showMeltingPanel({ saveJob: { mode: "success", jobId: result.job.id } });
      }
    }
  );
}

// ============================================================================
// Panel Open Flow (mini-button click)
// ============================================================================

/**
 * Open the panel with eager extraction + panel_init.
 * Called when user clicks the mini-button.
 *
 * 1. Runs extractJobData() locally (instant DOM parsing)
 * 2. Shows panel immediately with form pre-filled
 * 3. Sends panel_init to background for connection + draft check
 * 4. Updates panel when response arrives
 */
function openPanelWithCapture() {
  // Eager extraction (instant, local DOM parsing)
  const extracted = extractJobData();
  const url = window.location.href;
  let provider = "";
  try { provider = new URL(url).hostname; } catch { /* ignore */ }

  // Reset state and show panel with extracted data
  meltingPanelState = null;
  showMeltingPanel({
    connected: null, // waiting for panel_init
    activeTab: "save_job",
    hasDraft: false,
    saveJob: {
      mode: "form",
      title: extracted.title || "",
      company: extracted.company || "",
      companyDomain: extracted.company_domain || null,
      url: url,
      provider: provider,
      tier: extracted.tier,
    },
    autoFill: { mode: null },
  });

  // Ask background for connection + draft status
  chrome.runtime.sendMessage(
    { type: "panel_init", url },
    (response) => {
      if (chrome.runtime.lastError) {
        showMeltingPanel({ connected: false });
        return;
      }

      if (!response.connected) {
        showMeltingPanel({ connected: false });
        return;
      }

      // Connected — update draft info
      showMeltingPanel({
        connected: true,
        hasDraft: response.has_draft,
        activeTab: response.has_draft ? "auto_fill" : "save_job",
        autoFill: response.has_draft ? {
          mode: "draft_found",
          jobId: response.draft_data?.job_id,
          jobTitle: response.draft_data?.job_title,
          companyName: response.draft_data?.company_name,
        } : { mode: null },
      });
    }
  );
}

// ============================================================================
// Panel Position & Drag
// ============================================================================

function applyPanelPosition(host) {
  if (panelPosition) {
    host.style.bottom = "auto";
    host.style.right = "auto";
    host.style.left = `${panelPosition.x}px`;
    host.style.top = `${panelPosition.y}px`;
  }
}

function setupPanelDrag(shadow, host) {
  let isDragging = false;
  let startX, startY, startLeft, startTop;

  shadow.addEventListener("mousedown", (e) => {
    const header = e.target.closest(".melting-header");
    if (!header || e.target.closest(".melting-close")) return;

    isDragging = true;
    header.classList.add("dragging");

    const rect = host.getBoundingClientRect();
    startX = e.clientX;
    startY = e.clientY;
    startLeft = rect.left;
    startTop = rect.top;

    e.preventDefault();
  });

  document.addEventListener("mousemove", (e) => {
    if (!isDragging) return;

    const dx = e.clientX - startX;
    const dy = e.clientY - startY;

    let newX = startLeft + dx;
    let newY = startTop + dy;

    // Keep panel within viewport
    const panelWidth = 280;
    const panelHeight = host.offsetHeight || 150;
    newX = Math.max(0, Math.min(newX, window.innerWidth - panelWidth));
    newY = Math.max(0, Math.min(newY, window.innerHeight - panelHeight));

    host.style.bottom = "auto";
    host.style.right = "auto";
    host.style.left = `${newX}px`;
    host.style.top = `${newY}px`;

    panelPosition = { x: newX, y: newY };
  });

  document.addEventListener("mouseup", () => {
    if (!isDragging) return;
    isDragging = false;

    const header = shadow.querySelector(".melting-header");
    if (header) header.classList.remove("dragging");

    // Save position
    if (panelPosition) {
      chrome.storage.local.set({ meltingPanelPosition: panelPosition });
    }
  });
}

// ============================================================================
// Mini Button
// ============================================================================

function showMiniButton() {
  if (window !== window.top) return;
  if (meltingMiniBtnRoot) return;

  const host = document.createElement("div");
  host.id = "melting-ext-mini";

  host.style.cssText = `
    position: fixed !important;
    bottom: 20px !important;
    right: 20px !important;
    z-index: 2147483647 !important;
    display: block !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
  `;

  const shadow = host.attachShadow({ mode: "closed" });

  const style = document.createElement("style");
  style.textContent = getMiniBtnStyles();

  const btn = document.createElement("button");
  btn.className = "melting-mini-btn";
  btn.innerHTML = MELTING_LOGO_SVG;
  btn.title = "Open Melting panel";

  btn.addEventListener("click", () => {
    hideMiniButton();
    openPanelWithCapture();
  });

  shadow.appendChild(style);
  shadow.appendChild(btn);
  document.body.appendChild(host);

  meltingMiniBtnRoot = { host, shadow, btn };
}

function hideMiniButton() {
  if (meltingMiniBtnRoot) {
    meltingMiniBtnRoot.host.remove();
    meltingMiniBtnRoot = null;
  }
}

function hideMeltingPanel(showMini = true) {
  stopUrlWatcher();
  if (meltingPanelRoot) {
    meltingPanelRoot.host.remove();
    meltingPanelRoot = null;
    // Keep meltingPanelState so we can restore it when mini button is clicked
  }
  if (showMini) {
    showMiniButton();
  }
}

// ============================================================================
// URL Change Detection
//
// SPAs like LinkedIn change the URL via pushState without full page reloads.
// Poll location.href while the panel is open and re-extract when it changes.
// ============================================================================

function startUrlWatcher() {
  stopUrlWatcher();
  lastWatchedUrl = window.location.href;
  urlWatcherInterval = setInterval(() => {
    const currentUrl = window.location.href;
    if (currentUrl !== lastWatchedUrl) {
      lastWatchedUrl = currentUrl;
      onUrlChanged(currentUrl);
    }
  }, 500);
}

function stopUrlWatcher() {
  if (urlWatcherInterval) {
    clearInterval(urlWatcherInterval);
    urlWatcherInterval = null;
  }
  lastWatchedUrl = null;
}

/**
 * Called when URL changes while the panel is open.
 * Re-extracts job data and re-checks for drafts.
 */
function onUrlChanged(url) {
  if (!meltingPanelRoot || !meltingPanelState) return;

  const extracted = extractJobData();
  let provider = "";
  try { provider = new URL(url).hostname; } catch { /* ignore */ }

  // Update Save Job form with new extraction
  showMeltingPanel({
    saveJob: {
      mode: "form",
      title: extracted.title || "",
      company: extracted.company || "",
      companyDomain: extracted.company_domain || null,
      url: url,
      provider: provider,
      tier: extracted.tier,
    },
  });

  // Re-check for draft at the new URL
  chrome.runtime.sendMessage(
    { type: "panel_init", url },
    (response) => {
      if (chrome.runtime.lastError || !response?.connected) return;

      showMeltingPanel({
        hasDraft: response.has_draft,
        autoFill: response.has_draft ? {
          mode: "draft_found",
          jobId: response.draft_data?.job_id,
          jobTitle: response.draft_data?.job_title,
          companyName: response.draft_data?.company_name,
        } : { mode: null },
      });
    }
  );
}

export { showMeltingPanel, hideMeltingPanel, showMiniButton, hideMiniButton };
