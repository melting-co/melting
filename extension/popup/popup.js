/**
 * Melting Extension Popup Script
 *
 * Displays connection status and user info.
 */

const statusIndicator = document.getElementById("status-indicator");
const statusText = document.getElementById("status-text");
const userInfo = document.getElementById("user-info");
const userEmail = document.getElementById("user-email");
const loginPrompt = document.getElementById("login-prompt");
const errorMessage = document.getElementById("error-message");
const errorText = document.getElementById("error-text");
const retryButton = document.getElementById("retry-button");
const devPortInput = document.getElementById("dev-port");
const savePortButton = document.getElementById("save-port");

/**
 * Update the UI based on connection state.
 */
function updateUI(state, email) {
  // Reset all sections
  userInfo.classList.add("hidden");
  loginPrompt.classList.add("hidden");
  errorMessage.classList.add("hidden");

  // Reset indicator classes
  statusIndicator.className = "status-indicator";

  switch (state) {
    case "connected":
      statusIndicator.classList.add("connected");
      statusText.textContent = "Connected";
      if (email) {
        userEmail.textContent = email;
        userInfo.classList.remove("hidden");
      }
      break;

    case "connecting":
      statusIndicator.classList.add("connecting");
      statusText.textContent = "Connecting...";
      break;

    case "disconnected":
      statusIndicator.classList.add("disconnected");
      statusText.textContent = "Disconnected";
      errorText.textContent = "Connection lost. Retrying...";
      errorMessage.classList.remove("hidden");
      break;

    case "not_logged_in":
      statusIndicator.classList.add("not-logged-in");
      statusText.textContent = "Not logged in";
      loginPrompt.classList.remove("hidden");
      break;

    case "session_expired":
      statusIndicator.classList.add("not-logged-in");
      statusText.textContent = "Session expired";
      loginPrompt.classList.remove("hidden");
      break;

    case "error":
      statusIndicator.classList.add("disconnected");
      statusText.textContent = "Connection error";
      errorText.textContent = "Failed to connect. Click retry.";
      errorMessage.classList.remove("hidden");
      break;

    default:
      statusIndicator.classList.add("disconnected");
      statusText.textContent = "Unknown";
  }
}

/**
 * Get current state from background script.
 */
function refreshState() {
  chrome.runtime.sendMessage({ type: "getState" }, (response) => {
    if (chrome.runtime.lastError) {
      console.error("Error getting state:", chrome.runtime.lastError);
      updateUI("error", null);
      return;
    }
    updateUI(response.connectionState, response.userEmail);

    // Only show dev settings on localhost
    const devSettings = document.querySelector(".dev-settings");
    if (devSettings) {
      devSettings.classList.toggle("hidden", response.environment !== "localhost");
    }
  });
}

/**
 * Request reconnection.
 */
function retry() {
  chrome.runtime.sendMessage({ type: "connect" }, () => {
    refreshState();
  });
}

// Set up retry button
retryButton.addEventListener("click", retry);

/**
 * Load saved port from storage.
 */
function loadPort() {
  chrome.storage.local.get(["devPort"], (result) => {
    if (result.devPort) {
      devPortInput.value = result.devPort;
    }
  });
}

/**
 * Save port to storage and reconnect.
 */
function savePort() {
  const port = parseInt(devPortInput.value, 10);
  if (!port || port < 1 || port > 65535) {
    devPortInput.style.borderColor = "rgba(248,113,113,0.5)";
    return;
  }

  devPortInput.style.borderColor = "rgba(255,255,255,0.1)";
  chrome.storage.local.set({ devPort: port }, () => {
    // Visual feedback
    savePortButton.textContent = "Saved!";
    savePortButton.classList.add("saved");
    setTimeout(() => {
      savePortButton.textContent = "Save";
      savePortButton.classList.remove("saved");
    }, 1500);

    // Reconnect with new port
    chrome.runtime.sendMessage({ type: "reconnect" }, () => {
      refreshState();
    });
  });
}

// Set up save port button
savePortButton.addEventListener("click", savePort);

// Allow Enter key to save
devPortInput.addEventListener("keypress", (e) => {
  if (e.key === "Enter") {
    savePort();
  }
});

// Initial state load
loadPort();
refreshState();

// Listen for state changes from storage
chrome.storage.onChanged.addListener((changes, namespace) => {
  if (namespace === "local") {
    if (changes.connectionState || changes.userEmail) {
      const state = changes.connectionState?.newValue;
      const email = changes.userEmail?.newValue;
      if (state) {
        updateUI(state, email);
      }
    }
  }
});
