/**
 * Melting Extension Background Service Worker
 *
 * Manages WebSocket connection to the Melting backend for receiving commands.
 * Authentication uses the same session cookie as the web app.
 *
 * Connection states:
 * - disconnected: Not connected to backend
 * - connecting: Attempting to connect
 * - connected: Connected and authenticated
 * - error: Connection failed (will retry)
 */

// Debug logging - set to true during development
const DEBUG = false;

function debugLog(...args) {
  if (DEBUG) console.log("[Melting]", ...args);
}

// Configuration
const WS_URL_PROD = "wss://melting.live/api/extension/ws";
const DEFAULT_DEV_PORT = 8000;
const DEV_FRONTEND_PORT = 5174; // Vite dev server - cookie may be set here via proxy
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 16000, 30000]; // Exponential backoff, max 30s

// State
let websocket = null;
let connectionState = "disconnected";
let userEmail = null;
let reconnectAttempt = 0;
let reconnectTimeout = null;
let currentDevPort = DEFAULT_DEV_PORT;
let currentEnvironment = null; // 'localhost' or 'production'

// Track active tabs for form operations
const activeFormTabs = new Map(); // correlation_id -> tab_id

// Track pending responses for correlation IDs
const pendingResponses = new Map(); // correlation_id -> { resolve, reject, timeout }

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
};

function detectProvider(url) {
  const hostname = new URL(url).hostname;
  return ATS_PROVIDERS[hostname] || hostname;
}

/**
 * Get the WebSocket URL based on environment.
 * Uses localhost for development, production URL for melting.live sessions.
 */
function getWebSocketUrl() {
  if (currentEnvironment === "production") {
    return WS_URL_PROD;
  }
  return `ws://localhost:${currentDevPort}/api/extension/ws`;
}

/**
 * Update connection state and notify popup.
 */
function updateState(newState, email = null) {
  connectionState = newState;
  if (email !== null) {
    userEmail = email;
  }

  // Store state for popup to read
  chrome.storage.local.set({
    connectionState: connectionState,
    userEmail: userEmail,
  });

  debugLog(`State: ${connectionState}, User: ${userEmail || "none"}`);
}

/**
 * Load dev port from storage.
 */
async function loadDevPort() {
  return new Promise((resolve) => {
    chrome.storage.local.get(["devPort"], (result) => {
      if (result.devPort) {
        currentDevPort = result.devPort;
      }
      resolve(currentDevPort);
    });
  });
}

/**
 * Get session cookie from the Melting domain.
 * Returns the session_id cookie value or null if not found.
 * Also sets currentEnvironment based on which cookie source is found.
 *
 * IMPORTANT: Check production first to avoid stale localhost cookies
 * causing connection issues when users are on melting.live.
 */
async function getSessionCookie() {
  try {
    // If dev port is set (non-default), prioritize localhost over production
    // This allows developers to force local connection even with a production cookie
    if (currentDevPort !== DEFAULT_DEV_PORT) {
      debugLog(`Dev port override active (${currentDevPort}), checking localhost first`);
      const devPorts = [currentDevPort, DEV_FRONTEND_PORT];
      for (const port of devPorts) {
        const localCookie = await chrome.cookies.get({
          url: `http://localhost:${port}`,
          name: "session_id",
        });
        if (localCookie) {
          debugLog(`Found session cookie on localhost:${port}`);
          currentEnvironment = "localhost";
          return localCookie.value;
        }
      }
    }

    // Try production domain
    const prodCookie = await chrome.cookies.get({
      url: "https://melting.live",
      name: "session_id",
    });
    if (prodCookie) {
      debugLog("Found session cookie for melting.live");
      currentEnvironment = "production";
      return prodCookie.value;
    }

    // Fall back to localhost (development) - check backend port and frontend port
    const devPorts = [currentDevPort, DEV_FRONTEND_PORT];
    for (const port of devPorts) {
      const localCookie = await chrome.cookies.get({
        url: `http://localhost:${port}`,
        name: "session_id",
      });
      if (localCookie) {
        debugLog(`Found session cookie on localhost:${port}`);
        currentEnvironment = "localhost";
        return localCookie.value;
      }
    }

    debugLog("No session cookie found");
    currentEnvironment = null;
    return null;
  } catch (error) {
    console.error("[Melting] Failed to get session cookie:", error);
    currentEnvironment = null;
    return null;
  }
}

/**
 * Connect to the WebSocket server.
 */
async function connect() {
  if (websocket && websocket.readyState === WebSocket.OPEN) {
    debugLog("Already connected");
    return;
  }

  updateState("connecting");

  // Load port from storage before connecting
  await loadDevPort();

  // Get session token for authentication
  const token = await getSessionCookie();
  if (!token) {
    debugLog("No session cookie - user needs to log in");
    updateState("not_logged_in");
    return;
  }

  // Build WebSocket URL with token as query parameter
  const baseUrl = getWebSocketUrl();
  const url = `${baseUrl}?token=${encodeURIComponent(token)}`;
  debugLog(`Connecting to ${baseUrl}`);

  try {
    websocket = new WebSocket(url);

    websocket.onopen = () => {
      debugLog("WebSocket connected");
      reconnectAttempt = 0; // Reset reconnect counter on successful connection

      // Send ready message
      websocket.send(JSON.stringify({ type: "ready" }));
    };

    websocket.onmessage = (event) => {
      handleMessage(JSON.parse(event.data));
    };

    websocket.onclose = (event) => {
      debugLog(`WebSocket closed: ${event.code} ${event.reason}`);

      if (event.code === 4001) {
        // Not authenticated - user needs to log in
        updateState("not_logged_in");
        userEmail = null;
      } else if (event.code === 4002) {
        // Session expired
        updateState("session_expired");
        userEmail = null;
      } else {
        updateState("disconnected");
        scheduleReconnect();
      }
    };

    websocket.onerror = (error) => {
      console.error("[Melting] WebSocket error:", error);
      updateState("error");
    };
  } catch (error) {
    console.error("[Melting] Failed to create WebSocket:", error);
    updateState("error");
    scheduleReconnect();
  }
}

/**
 * Schedule a reconnection attempt with exponential backoff.
 */
function scheduleReconnect() {
  if (reconnectTimeout) {
    clearTimeout(reconnectTimeout);
  }

  const delay = RECONNECT_DELAYS[Math.min(reconnectAttempt, RECONNECT_DELAYS.length - 1)];
  debugLog(`Reconnecting in ${delay}ms (attempt ${reconnectAttempt + 1})`);

  reconnectTimeout = setTimeout(() => {
    reconnectAttempt++;
    connect();
  }, delay);
}

/**
 * Handle incoming WebSocket messages.
 */
function handleMessage(message) {
  const type = message.type;

  switch (type) {
    case "authenticated":
      updateState("connected", message.user_email);
      break;

    case "ping":
      // Respond to keepalive
      if (websocket && websocket.readyState === WebSocket.OPEN) {
        websocket.send(JSON.stringify({ type: "pong" }));
      }
      break;

    case "command":
      handleCommand(message);
      break;

    case "extract_form":
      handleExtractForm(message);
      break;

    case "fill_form":
      handleFillForm(message);
      break;

    case "submit_form":
      handleSubmitForm(message);
      break;

    case "draft_result":
    case "form_submitted_result":
    case "capture_job_result":
      // Response with correlation_id — resolve pending promise
      handleCorrelatedResponse(message);
      break;

    default:
      console.warn(`[Melting] Unknown message type: ${type}`);
  }
}

/**
 * Handle a response that includes a correlation_id, resolving the pending promise.
 */
function handleCorrelatedResponse(message) {
  const { correlation_id } = message;
  const pending = pendingResponses.get(correlation_id);

  if (pending) {
    clearTimeout(pending.timeout);
    pendingResponses.delete(correlation_id);
    pending.resolve(message);
  } else {
    console.warn(`[Melting] Received ${message.type} for unknown correlation_id: ${correlation_id}`);
  }
}

/**
 * Generate a unique correlation ID.
 */
function generateCorrelationId() {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Wait for a WebSocket response with a specific correlation ID.
 */
function waitForResponse(correlationId, timeoutMs = 10000) {
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      pendingResponses.delete(correlationId);
      reject(new Error("Response timeout"));
    }, timeoutMs);

    pendingResponses.set(correlationId, { resolve, reject, timeout });
  });
}

/**
 * Check if there's a saved draft for the current page URL.
 * Called from content script on page load.
 */
async function handleCheckDraftForPage(url) {
  if (!websocket || websocket.readyState !== WebSocket.OPEN) {
    return { has_draft: false };
  }

  const correlationId = generateCorrelationId();
  websocket.send(JSON.stringify({
    type: "check_draft",
    correlation_id: correlationId,
    url: url,
  }));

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
  if (!websocket || websocket.readyState !== WebSocket.OPEN) {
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
  websocket.send(JSON.stringify({
    type: "check_draft",
    correlation_id: correlationId,
    url: actualUrl,
    original_url: actualUrl !== url ? url : undefined,
  }));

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
  if (websocket && websocket.readyState === WebSocket.OPEN) {
    websocket.send(
      JSON.stringify({
        type: "response",
        correlation_id: correlation_id,
        ...response,
      })
    );
  }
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
 * Convert a Blob to base64 string.
 */
function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      // Remove the data URL prefix (e.g., "data:application/pdf;base64,")
      const base64 = reader.result.split(",")[1];
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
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

/**
 * Send a message back to the backend via WebSocket.
 */
function sendToBackend(message) {
  if (websocket && websocket.readyState === WebSocket.OPEN) {
    websocket.send(JSON.stringify(message));
    debugLog("Sent to backend:", message.type);
  } else {
    console.error("[Melting] Cannot send to backend - WebSocket not connected");
  }
}

/**
 * Disconnect from the WebSocket server.
 */
function disconnect() {
  if (reconnectTimeout) {
    clearTimeout(reconnectTimeout);
    reconnectTimeout = null;
  }

  if (websocket) {
    websocket.close();
    websocket = null;
  }

  updateState("disconnected");
}

// Clear stale filled-job state when user switches tabs or navigates away
chrome.tabs.onActivated.addListener(() => {
  chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
});
chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.url) {
    chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
  }
});

// Handle messages from popup
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  // Handle action-based messages (old style)
  if (message.action) {
    switch (message.action) {
      case "getState":
        sendResponse({
          connectionState: connectionState,
          userEmail: userEmail,
          environment: currentEnvironment,
        });
        break;

      case "connect":
        connect().then(() => sendResponse({ success: true }));
        return true; // Async response

      case "disconnect":
        disconnect();
        sendResponse({ success: true });
        break;

      case "reconnect":
        // Disconnect and reconnect with new settings
        disconnect();
        connect().then(() => sendResponse({ success: true }));
        return true; // Async response

      case "captureInit":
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
        return true; // Async response

      case "captureSubmit":
        (async () => {
          try {
            // Fail fast if not connected
            if (!websocket || websocket.readyState !== WebSocket.OPEN) {
              sendResponse({ success: false, error: "Connection lost. Reconnecting..." });
              return;
            }

            const correlationId = generateCorrelationId();
            websocket.send(JSON.stringify({
              type: "capture_job",
              correlation_id: correlationId,
              data: {
                title: message.title,
                company: message.company,
                company_domain: message.company_domain,
                url: message.url,
                provider: message.provider,
              },
            }));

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
        return true; // Async response

      default:
        sendResponse({ error: "Unknown action" });
    }
    return true;
  }

  if (message.type === "check_draft_for_page") {
    handleCheckDraftForPage(message.url)
      .then(sendResponse)
      .catch(() => sendResponse({ has_draft: false }));
    return true;
  }

  if (message.type === "check_and_fill_draft") {
    // tabId from popup, or sender.tab.id from content script
    const tabId = message.tabId || sender.tab?.id;
    const url = message.url || sender.tab?.url;
    if (!tabId || !url) {
      sendResponse({ success: false, error: "No valid tab" });
      return true;
    }
    handleCheckAndFillDraft(url, tabId)
      .then(result => {
        // Show in-page panel after successful fill
        if (result.success) {
          chrome.tabs.sendMessage(tabId, {
            type: "show_melting_panel",
            mode: "filled",
            job_id: result.job_id,
            job_title: result.job_title,
            company_name: result.company_name,
          }).catch(() => {}); // Ignore if content script not ready
        }
        sendResponse(result);
      })
      .catch(error => sendResponse({ success: false, error: error.message }));
    return true;
  }

  if (message.type === "mark_as_applied") {
    const { job_id } = message;
    if (!job_id || !websocket || websocket.readyState !== WebSocket.OPEN) {
      sendResponse({ success: false, error: "Not connected or missing job ID" });
      return true;
    }
    const correlationId = generateCorrelationId();
    websocket.send(JSON.stringify({
      type: "form_submitted",
      correlation_id: correlationId,
      job_id,
    }));
    waitForResponse(correlationId, 10000)
      .then(() => sendResponse({ success: true }))
      .catch(() => sendResponse({ success: false, error: "Backend did not confirm. Try again." }));
    return true;
  }

  return true;
});

// Listen for cookie changes to detect logout/session expiry
chrome.cookies.onChanged.addListener((changeInfo) => {
  const { cookie, removed } = changeInfo;

  // Only care about session_id cookie being removed
  if (cookie.name !== "session_id") {
    return;
  }

  // Check if it's from a domain we care about
  const isLocalhost = cookie.domain === "localhost";
  const isProduction = cookie.domain === "melting.live" || cookie.domain === ".melting.live";

  if (!isLocalhost && !isProduction) {
    return;
  }

  if (removed) {
    debugLog(`Session cookie removed for ${cookie.domain}`);

    // Only disconnect if we were connected to that environment
    if (
      (isLocalhost && currentEnvironment === "localhost") ||
      (isProduction && currentEnvironment === "production")
    ) {
      debugLog("Disconnecting due to logout");
      disconnect();
      userEmail = null;
      updateState("not_logged_in");
    }
  } else {
    // Cookie was added - try to connect if we're not already
    debugLog(`Session cookie added for ${cookie.domain}`);
    if (connectionState === "not_logged_in" || connectionState === "disconnected") {
      connect();
    }
  }
});

// Initialize on service worker start
debugLog("Extension service worker starting");
connect();

// Expose functions to global scope for devtools testing
// (ES modules are scoped, so we need to explicitly expose them)
self.handleExtractForm = handleExtractForm;
self.handleFillForm = handleFillForm;
self.handleSubmitForm = handleSubmitForm;
