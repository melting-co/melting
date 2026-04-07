/**
 * LinkedIn operation handlers: connect request automation.
 *
 * Handles the linkedin_connect WebSocket command from the backend.
 * Opens a LinkedIn profile tab, dispatches to content script for
 * DOM automation, and reports the result back via WebSocket.
 */

import { sendToBackend, debugLog } from './connection.js';

/**
 * Send message to content script with retry logic.
 * Handles cases where content script isn't ready yet (e.g., after navigation).
 */
async function sendMessageWithRetry(tabId, message, maxRetries = 3, delayMs = 500) {
  let lastError;

  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      const response = await chrome.tabs.sendMessage(tabId, message, { frameId: 0 });
      return response;
    } catch (error) {
      lastError = error;
      debugLog(`sendMessage attempt ${attempt + 1} failed:`, error.message);

      if (attempt < maxRetries - 1) {
        await new Promise(resolve => setTimeout(resolve, delayMs));
      }
    }
  }

  throw lastError;
}

/**
 * Wait for a tab to finish loading.
 */
function waitForTabLoad(tabId, timeout = 30000) {
  return new Promise((resolve, reject) => {
    const timeoutId = setTimeout(() => {
      chrome.tabs.onUpdated.removeListener(listener);
      reject(new Error("page_load_timeout"));
    }, timeout);

    const listener = (updatedTabId, changeInfo) => {
      if (updatedTabId === tabId && changeInfo.status === "complete") {
        clearTimeout(timeoutId);
        chrome.tabs.onUpdated.removeListener(listener);
        // Give LinkedIn extra time to render JS content
        setTimeout(resolve, 3000);
      }
    };

    chrome.tabs.onUpdated.addListener(listener);

    // Check if tab is already complete
    chrome.tabs.get(tabId, (tab) => {
      if (tab && tab.status === "complete") {
        clearTimeout(timeoutId);
        chrome.tabs.onUpdated.removeListener(listener);
        setTimeout(resolve, 3000);
      }
    });
  });
}

/**
 * Handle a linkedin_connect command from the backend.
 * Opens the LinkedIn profile, dispatches to content script, reports result.
 */
async function handleLinkedInConnect(message) {
  const { correlation_id, linkedin_url, message: connectNote } = message;
  debugLog(`LinkedIn connect: ${linkedin_url}`);

  let tab = null;

  try {
    tab = await chrome.tabs.create({ url: linkedin_url, active: true });
    debugLog(`Created tab ${tab.id} for LinkedIn connect`);

    await waitForTabLoad(tab.id);
    debugLog(`Tab ${tab.id} loaded`);

    const response = await sendMessageWithRetry(tab.id, {
      type: "linkedin_connect",
      connectNote,
    });

    debugLog("LinkedIn connect response:", response);

    sendToBackend({
      type: "linkedin_connect_result",
      correlation_id,
      success: response.success,
      error: response.error || null,
    });
  } catch (error) {
    debugLog("LinkedIn connect error:", error.message);

    sendToBackend({
      type: "linkedin_connect_result",
      correlation_id,
      success: false,
      error: error.message,
    });
  }
}

export { handleLinkedInConnect };
