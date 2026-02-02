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

// Configuration
const WS_URL_PROD = "wss://api.melting.live/api/extension/ws";
const DEFAULT_DEV_PORT = 8000;
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 16000, 30000]; // Exponential backoff, max 30s

// State
let websocket = null;
let connectionState = "disconnected";
let userEmail = null;
let reconnectAttempt = 0;
let reconnectTimeout = null;
let currentDevPort = DEFAULT_DEV_PORT;
let currentEnvironment = null; // 'localhost' or 'production'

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

  console.log(`[Melting] State: ${connectionState}, User: ${userEmail || "none"}`);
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
 */
async function getSessionCookie() {
  try {
    // Try localhost first (development)
    const localCookie = await chrome.cookies.get({
      url: `http://localhost:${currentDevPort}`,
      name: "session_id",
    });
    if (localCookie) {
      console.log("[Melting] Found session cookie for localhost");
      currentEnvironment = "localhost";
      return localCookie.value;
    }

    // Try production domain
    const prodCookie = await chrome.cookies.get({
      url: "https://melting.live",
      name: "session_id",
    });
    if (prodCookie) {
      console.log("[Melting] Found session cookie for melting.live");
      currentEnvironment = "production";
      return prodCookie.value;
    }

    console.log("[Melting] No session cookie found");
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
    console.log("[Melting] Already connected");
    return;
  }

  updateState("connecting");

  // Load port from storage before connecting
  await loadDevPort();

  // Get session token for authentication
  const token = await getSessionCookie();
  if (!token) {
    console.log("[Melting] No session cookie - user needs to log in");
    updateState("not_logged_in");
    return;
  }

  // Build WebSocket URL with token as query parameter
  const baseUrl = getWebSocketUrl();
  const url = `${baseUrl}?token=${encodeURIComponent(token)}`;
  console.log(`[Melting] Connecting to ${baseUrl}`);

  try {
    websocket = new WebSocket(url);

    websocket.onopen = () => {
      console.log("[Melting] WebSocket connected");
      reconnectAttempt = 0; // Reset reconnect counter on successful connection

      // Send ready message
      websocket.send(JSON.stringify({ type: "ready" }));
    };

    websocket.onmessage = (event) => {
      handleMessage(JSON.parse(event.data));
    };

    websocket.onclose = (event) => {
      console.log(`[Melting] WebSocket closed: ${event.code} ${event.reason}`);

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
  console.log(`[Melting] Reconnecting in ${delay}ms (attempt ${reconnectAttempt + 1})`);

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

    default:
      console.log(`[Melting] Unknown message type: ${type}`);
  }
}

/**
 * Handle a command from the backend.
 */
async function handleCommand(message) {
  const { correlation_id, command, payload } = message;
  console.log(`[Melting] Received command: ${command}`, payload);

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

// Handle messages from popup
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  switch (message.action) {
    case "getState":
      sendResponse({
        connectionState: connectionState,
        userEmail: userEmail,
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

    default:
      sendResponse({ error: "Unknown action" });
  }

  return true; // Keep message channel open for async response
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
    console.log(`[Melting] Session cookie removed for ${cookie.domain}`);

    // Only disconnect if we were connected to that environment
    if (
      (isLocalhost && currentEnvironment === "localhost") ||
      (isProduction && currentEnvironment === "production")
    ) {
      console.log("[Melting] Disconnecting due to logout");
      disconnect();
      userEmail = null;
      updateState("not_logged_in");
    }
  } else {
    // Cookie was added - try to connect if we're not already
    console.log(`[Melting] Session cookie added for ${cookie.domain}`);
    if (connectionState === "not_logged_in" || connectionState === "disconnected") {
      connect();
    }
  }
});

// Initialize on service worker start
console.log("[Melting] Extension service worker starting");
connect();
