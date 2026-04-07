/**
 * WebSocket connection lifecycle and state management.
 *
 * Owns all WebSocket state: connect, disconnect, reconnect, send, receive.
 * Other modules interact with the backend exclusively through exports from here.
 */

import { handleCommand, handleExtractForm, handleFillForm, handleSubmitForm } from './form-ops.js';
import { handleLinkedInConnect } from './linkedin-ops.js';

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

// Track pending responses for correlation IDs
const pendingResponses = new Map(); // correlation_id -> { resolve, reject, timeout }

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
      handleWsMessage(JSON.parse(event.data));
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
function handleWsMessage(message) {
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

    case "linkedin_connect":
      handleLinkedInConnect(message);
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

export {
  connect,
  disconnect,
  sendToBackend,
  waitForResponse,
  generateCorrelationId,
  debugLog,
  blobToBase64,
};

// Getter exports (since we can't export let bindings directly)
export function getConnectionState() { return connectionState; }
export function getUserEmail() { return userEmail; }
export function getEnvironment() { return currentEnvironment; }
export function isConnected() { return websocket && websocket.readyState === WebSocket.OPEN; }

/**
 * Wait for WebSocket to reach connected + authenticated state.
 * Resolves immediately if already connected, otherwise polls.
 * Rejects after timeoutMs if connection doesn't complete.
 */
export function waitForConnection(timeoutMs = 3000) {
  if (connectionState === "connected") return Promise.resolve();

  return new Promise((resolve, reject) => {
    const start = Date.now();
    const interval = setInterval(() => {
      if (connectionState === "connected") {
        clearInterval(interval);
        resolve();
      } else if (Date.now() - start >= timeoutMs) {
        clearInterval(interval);
        reject(new Error("Connection timeout"));
      }
    }, 100);
  });
}
