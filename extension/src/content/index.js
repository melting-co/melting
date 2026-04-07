/**
 * Melting Extension Content Script — Entry Point
 *
 * Wires modules together, registers message listeners, triggers
 * mini-button on load, and checks for auto-fill drafts.
 */

import { extractJobData } from './capture/index.js';
import { findApplicationForm, extractFormFields, fillFormFields, submitForm, findApplyButton, findSubmitButton } from './form/index.js';
import { handleLinkedInConnect } from './linkedin/connect.js';
import { showMeltingPanel, showMiniButton } from './panel.js';

// Debug logging
const DEBUG = false;
function debugLog(...args) {
  if (DEBUG) console.log("[Melting]", ...args);
}

debugLog("Content script loaded on:", window.location.href);

// ============================================================================
// Message handling (from background script)
// ============================================================================

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  debugLog("Content script received message:", message.type);

  if (message.type === "extract_form") {
    findApplicationForm()
      .then((result) => {
        debugLog("Form extraction result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form extraction error:", error);
        sendResponse({ found: false, error: error.message });
      });
    return true;
  }

  if (message.type === "fill_form") {
    fillFormFields(message.fields)
      .then((result) => {
        debugLog("Form fill result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form fill error:", error);
        sendResponse({ success: false, error: error.message });
      });
    return true;
  }

  if (message.type === "submit_form") {
    submitForm()
      .then((result) => {
        debugLog("Form submit result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form submit error:", error);
        sendResponse({ success: false, error: error.message });
      });
    return true;
  }

  if (message.type === "show_melting_panel") {
    showMeltingPanel(message);
    sendResponse({ ok: true });
    return;
  }

  if (message.type === "ping") {
    sendResponse({ ok: true });
    return;
  }

  if (message.type === "linkedin_connect") {
    handleLinkedInConnect(message.connectNote)
      .then((result) => {
        debugLog("LinkedIn connect result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] LinkedIn connect error:", error);
        sendResponse({ success: false, error: error.message });
      });
    return true;
  }

  if (message.type === "extract_job_data") {
    try {
      const result = extractJobData();
      debugLog("Job data extraction result:", result);
      sendResponse(result);
    } catch (error) {
      console.error("[Melting] Job data extraction error:", error);
      sendResponse({ title: "", company: "", company_domain: null, tier: 3 });
    }
    return;
  }

  return false;
});

// ============================================================================
// Message handling for main world test interface
// ============================================================================

window.addEventListener("message", async (event) => {
  if (event.source !== window) return;
  if (!event.data?.type?.startsWith("__melting_")) return;

  const { type, id } = event.data;

  if (type === "__melting_extract_fields") {
    const result = await extractFormFields();
    window.postMessage({ type: "__melting_extract_fields_result", id, result }, "*");
  } else if (type === "__melting_find_form") {
    const result = await findApplicationForm();
    window.postMessage({ type: "__melting_find_form_result", id, result }, "*");
  } else if (type === "__melting_find_apply_button") {
    const btn = findApplyButton();
    const result = btn ? { found: true, text: btn.textContent.trim() } : { found: false };
    window.postMessage({ type: "__melting_find_apply_button_result", id, result }, "*");
  } else if (type === "__melting_find_submit_button") {
    const result = findSubmitButton();
    window.postMessage({ type: "__melting_find_submit_button_result", id, result }, "*");
  } else if (type === "__melting_fill_fields") {
    const result = await fillFormFields(event.data.fields);
    window.postMessage({ type: "__melting_fill_fields_result", id, result }, "*");
  } else if (type === "__melting_extract_job_data") {
    const result = extractJobData();
    window.postMessage({ type: "__melting_extract_job_data_result", id, result }, "*");
  }
});

// ============================================================================
// Mini-button + auto-draft-check on page load
// ============================================================================

if (
  window === window.top &&
  window.location.protocol.startsWith("http") &&
  !window.location.hostname.includes("melting")
) {
  // Always show mini-button on every page
  showMiniButton();

  // Auto-check for draft — if found, open panel with auto-fill tab
  chrome.runtime.sendMessage(
    { type: "check_draft_for_page", url: window.location.href },
    (result) => {
      if (chrome.runtime.lastError) return;
      if (result?.has_draft) {
        showMeltingPanel({
          connected: true,
          hasDraft: true,
          activeTab: "auto_fill",
          autoFill: {
            mode: "draft_found",
            jobId: result.job_id,
            jobTitle: result.job_title,
            companyName: result.company_name,
          },
        });
      }
    }
  );
}

debugLog("Content script ready (isolated world).");
