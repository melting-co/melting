/**
 * Unified message router.
 *
 * Single chrome.runtime.onMessage handler that dispatches to the appropriate
 * module. Uses message.type for all messages (popup migrated from action to type).
 */

import { connect, disconnect, getConnectionState, getUserEmail, getEnvironment } from './connection.js';
import { handleCaptureInit, handleCaptureSubmit, handleCheckDraftForPage, handlePanelInit } from './capture.js';
import { handleCheckAndFillDraft, handleMarkAsApplied } from './form-ops.js';

export function onMessage(message, sender, sendResponse) {
  switch (message.type) {
    // From popup
    case "getState":
      sendResponse({
        connectionState: getConnectionState(),
        userEmail: getUserEmail(),
        environment: getEnvironment(),
      });
      break;

    case "connect":
      connect().then(() => sendResponse({ success: true }));
      return true;

    case "disconnect":
      disconnect();
      sendResponse({ success: true });
      break;

    case "reconnect":
      disconnect();
      connect().then(() => sendResponse({ success: true }));
      return true;

    case "captureInit":
      handleCaptureInit(sendResponse);
      return true;

    case "captureSubmit":
      handleCaptureSubmit(message, sendResponse);
      return true;

    // From content script (panel)
    case "panel_init":
      handlePanelInit(message, sendResponse);
      return true;

    case "capture_submit":
      handleCaptureSubmit(message, sendResponse);
      return true;

    // From content script
    case "check_draft_for_page":
      handleCheckDraftForPage(message.url)
        .then(sendResponse)
        .catch(() => sendResponse({ has_draft: false }));
      return true;

    case "check_and_fill_draft": {
      const tabId = message.tabId || sender.tab?.id;
      const url = message.url || sender.tab?.url;
      if (!tabId || !url) {
        sendResponse({ success: false, error: "No valid tab" });
        return true;
      }
      handleCheckAndFillDraft(url, tabId)
        .then(result => {
          if (result.success) {
            chrome.tabs.sendMessage(tabId, {
              type: "show_melting_panel",
              mode: "filled",
              job_id: result.job_id,
              job_title: result.job_title,
              company_name: result.company_name,
            }).catch(() => {});
          }
          sendResponse(result);
        })
        .catch(error => sendResponse({ success: false, error: error.message }));
      return true;
    }

    case "mark_as_applied":
      handleMarkAsApplied(message, sendResponse);
      return true;
  }

  return true;
}
