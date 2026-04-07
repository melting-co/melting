/**
 * Form operation handlers: extract, fill, submit, and draft matching.
 *
 * Handles WebSocket commands for form automation and the check-and-fill
 * draft workflow triggered by content scripts.
 */

import { isConnected, sendToBackend, waitForResponse, generateCorrelationId, debugLog, blobToBase64 } from './connection.js';

// Track active tabs for form operations
const activeFormTabs = new Map(); // correlation_id -> tab_id

/**
 * Check for a saved draft and fill the form if found.
 * Called from popup when user clicks "Check & Auto-Fill".
 *
 * Since form selectors are session-specific (dynamic IDs), we:
 * 1. Extract the current form structure to get current selectors and labels
 * 2. Fetch the saved draft (which has labels and values)
 * 3. Match draft fields to current fields by label
 * 4. Fill using the current selectors
 */
async function handleCheckAndFillDraft(url, tabId) {
  // Check if WebSocket is connected
  if (!isConnected()) {
    return { success: false, error: "Extension not connected to Melting" };
  }

  // Step 1: Extract current form structure (follow redirects like handleExtractForm)
  let currentForm;
  try {
    currentForm = await sendMessageWithRetry(tabId, {
      type: "extract_form",
      correlation_id: generateCorrelationId(),
    });

    // Follow apply_button_url redirects (iframe detection, /apply fallback, etc.)
    const MAX_REDIRECTS = 3;
    let redirectCount = 0;
    while (currentForm.apply_button_url && redirectCount < MAX_REDIRECTS) {
      redirectCount++;
      debugLog(`[AutoFill] Following redirect (hop ${redirectCount}): ${currentForm.apply_button_url}`);
      await chrome.tabs.update(tabId, { url: currentForm.apply_button_url });
      await waitForTabLoad(tabId);

      currentForm = await sendMessageWithRetry(tabId, {
        type: "extract_form",
        correlation_id: generateCorrelationId(),
      });
    }
  } catch (error) {
    return { success: false, error: "Could not analyze form. Try refreshing." };
  }

  if (!currentForm.found || !currentForm.inputs || currentForm.inputs.length === 0) {
    return { success: false, error: "No form found on this page" };
  }

  // Use the actual page URL for draft lookup (may have changed after redirects)
  const actualUrl = (await chrome.tabs.get(tabId)).url;

  // Step 2: Query backend for draft
  // Send both the actual URL (after redirects) and the original URL so the
  // backend can match on either form_url or application_url
  const correlationId = generateCorrelationId();
  sendToBackend({
    type: "check_draft",
    correlation_id: correlationId,
    url: actualUrl,
    original_url: actualUrl !== url ? url : undefined,
  });

  let response;
  try {
    response = await waitForResponse(correlationId, 10000);
  } catch (error) {
    return { success: false, error: "Request timed out" };
  }

  if (!response.has_draft) {
    return { success: false, no_draft: true };
  }

  // Step 3: Match draft fields to current form fields by label
  const draftFields = response.draft.fields;
  const matchedFields = matchFieldsByLabel(draftFields, currentForm.inputs);

  if (matchedFields.length === 0) {
    debugLog("No fields matched by label");
    return { success: false, error: "Could not match saved fields to current form" };
  }

  debugLog(`Matched ${matchedFields.length}/${draftFields.length} fields by label`);

  // Step 4: Process fields (resolve file URLs to base64)
  const processedFields = await processFieldsForContentScript(matchedFields);

  // Step 5: Send fill command to content script (target main frame)
  try {
    const fillResult = await chrome.tabs.sendMessage(tabId, {
      type: "fill_form",
      fields: processedFields,
    }, { frameId: 0 });

    if (fillResult.success) {
      return {
        success: true,
        job_id: response.draft.job_id,
        job_title: response.draft.job_title,
        company_name: response.draft.company_name,
      };
    } else {
      return {
        success: false,
        error: fillResult.error || "Failed to fill some fields",
      };
    }
  } catch (error) {
    return {
      success: false,
      error: "Could not communicate with page. Try refreshing.",
    };
  }
}

/**
 * Match draft fields to current form fields by label.
 *
 * Draft fields have: {selector (stale), value, label?, file_key?}
 * Current form fields have: {selector (current), label, type, ...}
 *
 * Strategy:
 * 1. Match by label (most reliable across sessions)
 * 2. Fallback: Match by field type if unique (e.g., only one file input)
 *
 * Returns array of fields with current selectors and draft values.
 */
function matchFieldsByLabel(draftFields, currentFormFields) {
  const matched = [];
  const matchedCurrentFields = new Set(); // Track which current fields have been matched

  // Build maps for matching
  const labelToCurrentField = new Map();
  const typeToCurrentFields = new Map(); // type -> array of fields

  for (const field of currentFormFields) {
    // Index by normalized label
    if (field.label) {
      const normalizedLabel = normalizeLabel(field.label);
      labelToCurrentField.set(normalizedLabel, field);
    }

    // Index by type for fallback matching
    const type = field.type || "text";
    if (!typeToCurrentFields.has(type)) {
      typeToCurrentFields.set(type, []);
    }
    typeToCurrentFields.get(type).push(field);
  }

  for (const draftField of draftFields) {
    let matchedField = null;

    // Strategy 1: Match by label
    if (draftField.label) {
      const normalizedLabel = normalizeLabel(draftField.label);
      const currentField = labelToCurrentField.get(normalizedLabel);

      if (currentField && !matchedCurrentFields.has(currentField.selector)) {
        matchedField = currentField;
        debugLog(`Matched field by label: "${draftField.label}"`);
      }
    }

    // Strategy 2: Fallback for file inputs (usually unique on form)
    if (!matchedField && draftField.file_key) {
      const fileFields = typeToCurrentFields.get("file") || [];
      const unmatchedFileFields = fileFields.filter(f => !matchedCurrentFields.has(f.selector));

      if (unmatchedFileFields.length === 1) {
        matchedField = unmatchedFileFields[0];
        debugLog("Matched file field by type uniqueness");
      }
    }

    if (matchedField) {
      matchedCurrentFields.add(matchedField.selector);

      const result = {
        selector: matchedField.selector,
        value: draftField.value,
      };
      // Propagate field type (draft takes priority, fall back to current form)
      const fieldType = draftField.type || matchedField.type;
      if (fieldType) {
        result.type = fieldType;
      }
      // Copy file-related fields (file_url from backend, or legacy file_key)
      if (draftField.file_url) {
        result.file_url = draftField.file_url;
        result.file_name = draftField.file_name;
      } else if (draftField.file_key) {
        result.file_key = draftField.file_key;
      }
      matched.push(result);
    } else {
      debugLog(`Could not match field: label="${draftField.label || 'none'}", file_key=${draftField.file_key || 'none'}`);
    }
  }

  return matched;
}

/**
 * Normalize a label for matching.
 * Removes extra whitespace, converts to lowercase, removes common suffixes.
 */
function normalizeLabel(label) {
  return label
    .toLowerCase()
    .replace(/\s+/g, " ")
    .replace(/[*:?]/g, "") // Remove required markers
    .trim();
}

/**
 * Handle a command from the backend.
 */
async function handleCommand(message) {
  const { correlation_id, command, payload } = message;
  debugLog(`Received command: ${command}`, payload);

  let response;

  try {
    switch (command) {
      case "navigate":
        // Navigate to a URL in the active tab
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        await chrome.tabs.update(tab.id, { url: payload.url });
        response = { success: true };
        break;

      case "get_page_info":
        // Get information about the current page (for Phase 2+)
        const [activeTab] = await chrome.tabs.query({ active: true, currentWindow: true });
        response = {
          success: true,
          url: activeTab.url,
          title: activeTab.title,
        };
        break;

      default:
        response = {
          success: false,
          error: `Unknown command: ${command}`,
        };
    }
  } catch (error) {
    response = {
      success: false,
      error: error.message,
    };
  }

  // Send response back to backend
  sendToBackend({
    type: "response",
    correlation_id: correlation_id,
    ...response,
  });
}

/**
 * Handle extract_form command: open tab, extract form fields, return structure.
 *
 * Handles the case where the form is on a different page (e.g., job listing page
 * has an Apply button that navigates to the actual application form).
 */
async function handleExtractForm(message) {
  const { url, correlation_id } = message;
  debugLog(`Extracting form from: ${url}`);

  let tab = null;

  try {
    // Open new tab with the URL
    tab = await chrome.tabs.create({ url, active: true });
    activeFormTabs.set(correlation_id, tab.id);
    debugLog(`Created tab ${tab.id} for form extraction`);

    // Wait for tab to finish loading
    await waitForTabLoad(tab.id);
    debugLog(`Tab ${tab.id} loaded`);

    // Get initial URL for comparison
    const initialUrl = (await chrome.tabs.get(tab.id)).url;

    // Send message to content script to extract form
    let response = await sendMessageWithRetry(tab.id, {
      type: "extract_form",
      correlation_id,
    });

    debugLog("Form extraction response:", response);

    // Follow apply_button_url redirects (may chain: listing → /apply → ATS iframe)
    const MAX_REDIRECTS = 3;
    let redirectCount = 0;
    while (response.apply_button_url && redirectCount < MAX_REDIRECTS) {
      redirectCount++;
      debugLog(`Following apply URL (hop ${redirectCount}): ${response.apply_button_url}`);
      await chrome.tabs.update(tab.id, { url: response.apply_button_url });
      await waitForTabLoad(tab.id);

      // Extract form from the new page
      response = await sendMessageWithRetry(tab.id, {
        type: "extract_form",
        correlation_id,
      });

      debugLog(`Hop ${redirectCount} extraction response:`, response);
      response.initial_url = url;
      response.navigated = true;
    }

    // If content script clicked Apply and form still not found, it might have
    // triggered a full page navigation. Check if URL changed and retry.
    if (!response.found && !response.apply_button_url && response.navigated !== false) {
      const currentUrl = (await chrome.tabs.get(tab.id)).url;

      if (currentUrl !== initialUrl) {
        debugLog(`Page navigated to ${currentUrl}, retrying extraction`);

        // Wait for the new page to fully load
        await waitForTabLoad(tab.id);

        // Try extraction again on the new page
        response = await sendMessageWithRetry(tab.id, {
          type: "extract_form",
          correlation_id,
        });

        debugLog("Retry extraction response:", response);

        // Update URLs in response
        response.initial_url = initialUrl;
        response.final_url = currentUrl;
        response.navigated = true;
      }
    }

    // Send response back to backend
    sendToBackend({
      type: "form_structure",
      correlation_id,
      tab_id: tab.id,
      ...response,
    });
  } catch (error) {
    console.error(`[Melting] Form extraction error:`, error);

    sendToBackend({
      type: "form_structure",
      correlation_id,
      found: false,
      error: error.message,
      tab_id: tab?.id || null,
    });
  }
}

/**
 * Handle fill_form command: fill form fields in an existing tab.
 *
 * Expects message to contain:
 * - tab_id: Chrome tab ID to fill
 * - correlation_id: For response matching
 * - fields: Array of {selector, value, file_url?, file_name?}
 *
 * For file fields, background.js fetches the file (to avoid CORS issues in content script)
 * and passes base64 data to the content script.
 */
async function handleFillForm(message) {
  const { tab_id, correlation_id, fields, job_id } = message;
  debugLog(`Filling form in tab ${tab_id} with ${fields.length} fields`);

  try {
    const tab = await chrome.tabs.get(tab_id);
    if (!tab) {
      sendToBackend({
        type: "fill_result",
        correlation_id,
        success: false,
        error: "Tab not found",
      });
      return;
    }

    const processedFields = await processFieldsForContentScript(fields);

    const response = await sendMessageWithRetry(tab_id, {
      type: "fill_form",
      fields: processedFields,
    });

    debugLog("Form fill response:", response);

    sendToBackend({
      type: "fill_result",
      correlation_id,
      ...response,
    });

    if (response.success && job_id) {
      chrome.storage.local.set({
        filledJobId: job_id,
        filledJobTitle: message.job_title || null,
        filledCompanyName: message.company_name || null,
      });

      // Show in-page panel so user can mark as applied
      chrome.tabs.sendMessage(tab_id, {
        type: "show_melting_panel",
        mode: "filled",
        job_id: job_id,
        job_title: message.job_title,
        company_name: message.company_name,
      }).catch(() => {}); // Ignore if content script not ready
    }
  } catch (error) {
    console.error(`[Melting] Form fill error:`, error);

    sendToBackend({
      type: "fill_result",
      correlation_id,
      success: false,
      error: error.message,
    });
  }
}

/**
 * Handle submit_form command: click submit button and detect outcome.
 *
 * Expects message to contain:
 * - tab_id: Chrome tab ID where form is open
 * - correlation_id: For response matching
 */
async function handleSubmitForm(message) {
  const { tab_id, correlation_id } = message;
  debugLog(`Submitting form in tab ${tab_id}`);

  try {
    // Verify tab exists
    const tab = await chrome.tabs.get(tab_id);
    if (!tab) {
      sendToBackend({
        type: "submit_result",
        correlation_id,
        success: false,
        error: "Tab not found",
      });
      return;
    }

    // Send message to content script to click submit
    const response = await sendMessageWithRetry(tab_id, {
      type: "submit_form",
      correlation_id,
    });

    debugLog("Form submit response:", response);

    // Send response back to backend
    sendToBackend({
      type: "submit_result",
      correlation_id,
      ...response,
    });
  } catch (error) {
    console.error(`[Melting] Form submit error:`, error);

    sendToBackend({
      type: "submit_result",
      correlation_id,
      success: false,
      error: error.message,
    });
  }
}

/**
 * Process fields before sending to content script.
 * Fetches file URLs and converts to base64 data since content scripts
 * cannot fetch from cross-origin URLs (like GCS signed URLs).
 */
async function processFieldsForContentScript(fields) {
  const processedFields = [];

  for (const field of fields) {
    if (field.file_url) {
      // Fetch the file and convert to base64
      try {
        debugLog(`Fetching file: ${field.file_url.substring(0, 100)}...`);
        const response = await fetch(field.file_url);
        if (!response.ok) {
          processedFields.push({
            ...field,
            file_url: undefined,
            file_error: `Failed to fetch file: ${response.status}`,
          });
          continue;
        }

        const blob = await response.blob();
        const base64 = await blobToBase64(blob);

        processedFields.push({
          selector: field.selector,
          file_name: field.file_name || "file",
          file_data: base64,
          file_type: blob.type || "application/octet-stream",
        });
        debugLog(`File fetched and converted to base64: ${field.file_name}`);
      } catch (error) {
        console.error(`[Melting] Failed to fetch file:`, error);
        processedFields.push({
          ...field,
          file_url: undefined,
          file_error: error.message,
        });
      }
    } else {
      // Pass through non-file fields as-is
      processedFields.push(field);
    }
  }

  return processedFields;
}

/**
 * Handle mark_as_applied message from content script panel.
 */
function handleMarkAsApplied(message, sendResponse) {
  const { job_id } = message;
  if (!job_id || !isConnected()) {
    sendResponse({ success: false, error: "Not connected or missing job ID" });
    return;
  }
  const correlationId = generateCorrelationId();
  sendToBackend({
    type: "form_submitted",
    correlation_id: correlationId,
    job_id,
  });
  waitForResponse(correlationId, 10000)
    .then(() => sendResponse({ success: true }))
    .catch(() => sendResponse({ success: false, error: "Backend did not confirm. Try again." }));
}

/**
 * Send message to content script with retry logic.
 * Handles cases where content script isn't ready yet (e.g., after navigation).
 */
async function sendMessageWithRetry(tabId, message, maxRetries = 3, delayMs = 500) {
  let lastError;

  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      // Target main frame (frameId: 0) to avoid issues with all_frames: true
      // sending messages to iframes that may not have forms
      const response = await chrome.tabs.sendMessage(tabId, message, { frameId: 0 });
      return response;
    } catch (error) {
      lastError = error;
      debugLog(`sendMessage attempt ${attempt + 1} failed:`, error.message);

      // Wait before retrying (content script may not be injected yet)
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
      reject(new Error("Tab load timeout"));
    }, timeout);

    const listener = (updatedTabId, changeInfo) => {
      if (updatedTabId === tabId && changeInfo.status === "complete") {
        clearTimeout(timeoutId);
        chrome.tabs.onUpdated.removeListener(listener);
        // Give page extra time to render JS content and pass Cloudflare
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

export {
  handleCheckAndFillDraft,
  handleCommand,
  handleExtractForm,
  handleFillForm,
  handleSubmitForm,
  handleMarkAsApplied,
  matchFieldsByLabel,
};
