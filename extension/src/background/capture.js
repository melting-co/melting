/**
 * ATS provider detection and job capture handlers.
 *
 * Handles captureInit (extract job data from active tab) and
 * captureSubmit (send captured job to backend via WebSocket).
 */

import { isConnected, sendToBackend, waitForResponse, generateCorrelationId, debugLog, waitForConnection } from './connection.js';

// ATS provider detection from hostname
const ATS_PROVIDERS = {
  "jobs.ashbyhq.com": "ashby",
  "jobs.lever.co": "lever",
  "boards.greenhouse.io": "greenhouse",
  "job-boards.greenhouse.io": "greenhouse",
  "www.linkedin.com": "linkedin",
  "linkedin.com": "linkedin",
  "www.workatastartup.com": "waas",
  "workatastartup.com": "waas",
  "wellfound.com": "wellfound",
  "www.wellfound.com": "wellfound",
  "jobs.dover.com": "dover",
  "apply.workable.com": "workable",
  "www.viberoles.com": "viberoles",
  "viberoles.com": "viberoles",
  "zensearch.jobs": "zensearch",
  "www.zensearch.jobs": "zensearch",
};

function detectProvider(url) {
  const hostname = new URL(url).hostname;
  return ATS_PROVIDERS[hostname] || hostname;
}

/**
 * Handle captureInit: extract job data from the active tab.
 */
function handleCaptureInit(sendResponse) {
  (async () => {
    try {
      // Get the active tab
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (!tab) {
        sendResponse({ success: true, data: { title: "", company: "", company_domain: null, url: "", provider: "", tier: 3 } });
        return;
      }

      const url = tab.url;
      const provider = detectProvider(url);

      // Send extract_job_data to content script in main frame only
      let extracted;
      try {
        extracted = await chrome.tabs.sendMessage(tab.id, { type: "extract_job_data" }, { frameId: 0 });
      } catch (e) {
        // Content script not loaded or errored — return empty for manual entry
        debugLog("Content script extraction failed:", e.message);
        extracted = { title: "", company: "", company_domain: null, tier: 3 };
      }

      sendResponse({
        success: true,
        data: {
          title: extracted.title || "",
          company: extracted.company || "",
          company_domain: extracted.company_domain || null,
          url: url,
          provider: provider,
          tier: extracted.tier || 3,
        },
      });
    } catch (e) {
      console.error("[Melting] captureInit error:", e);
      sendResponse({ success: false, error: e.message });
    }
  })();
}

/**
 * Handle captureSubmit: send captured job data to backend via WebSocket.
 */
function handleCaptureSubmit(message, sendResponse) {
  (async () => {
    try {
      // Fail fast if not connected
      if (!isConnected()) {
        sendResponse({ success: false, error: "Connection lost. Reconnecting..." });
        return;
      }

      const correlationId = generateCorrelationId();
      sendToBackend({
        type: "capture_job",
        correlation_id: correlationId,
        data: {
          title: message.title,
          company: message.company,
          company_domain: message.company_domain,
          url: message.url,
          provider: message.provider,
        },
      });

      // Wait for backend response (10s timeout)
      const response = await waitForResponse(correlationId, 10000);

      if (response.error) {
        sendResponse({ success: false, error: response.error });
      } else {
        sendResponse({ success: true, data: response.data });
      }
    } catch (e) {
      if (e.message === "Response timeout") {
        sendResponse({ success: false, error: "Request timed out. Try again." });
      } else {
        console.error("[Melting] captureSubmit error:", e);
        sendResponse({ success: false, error: e.message });
      }
    }
  })();
}

/**
 * Check if there's a saved draft for the current page URL.
 * Called from content script on page load.
 */
async function handleCheckDraftForPage(url) {
  if (!isConnected()) {
    return { has_draft: false };
  }

  const correlationId = generateCorrelationId();
  sendToBackend({
    type: "check_draft",
    correlation_id: correlationId,
    url: url,
  });

  try {
    const response = await waitForResponse(correlationId, 5000);
    return {
      has_draft: response.has_draft,
      job_id: response.draft?.job_id,
      job_title: response.draft?.job_title,
      company_name: response.draft?.company_name,
    };
  } catch {
    return { has_draft: false };
  }
}

/**
 * Handle panel_init: wait for connection, then check for draft.
 * Called when content script opens the panel via mini-button click.
 */
function handlePanelInit(message, sendResponse) {
  (async () => {
    try {
      await waitForConnection(3000);
    } catch {
      sendResponse({ connected: false });
      return;
    }

    // Connected — check for draft at this URL
    const draftResult = await handleCheckDraftForPage(message.url);
    sendResponse({
      connected: true,
      has_draft: draftResult.has_draft,
      draft_data: draftResult.has_draft ? {
        job_id: draftResult.job_id,
        job_title: draftResult.job_title,
        company_name: draftResult.company_name,
      } : null,
    });
  })();
}

export { ATS_PROVIDERS, detectProvider, handleCaptureInit, handleCaptureSubmit, handleCheckDraftForPage, handlePanelInit };
