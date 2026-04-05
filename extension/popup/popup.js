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
  chrome.runtime.sendMessage({ action: "getState" }, (response) => {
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
  chrome.runtime.sendMessage({ action: "connect" }, () => {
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
    chrome.runtime.sendMessage({ action: "reconnect" }, () => {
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

// ============================================================================
// Tab Switching
// ============================================================================

const tabButtons = document.querySelectorAll(".tab-button");
const tabPanels = document.querySelectorAll(".tab-panel");

function switchTab(tabName) {
  tabButtons.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });

  if (tabName === "capture") {
    initCapture();
  }
}

tabButtons.forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

// "Go to Status" link inside capture tab
document.querySelectorAll(".tab-link-button").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.switchTab));
});

// ============================================================================
// Capture Form
// ============================================================================

// Capture state elements
const captureStates = {
  notConnected: document.getElementById("capture-not-connected"),
  extracting: document.getElementById("capture-extracting"),
  form: document.getElementById("capture-form"),
  success: document.getElementById("capture-success"),
  duplicate: document.getElementById("capture-duplicate"),
  error: document.getElementById("capture-error"),
};

const captureTitleInput = document.getElementById("capture-title");
const captureCompanyInput = document.getElementById("capture-company");
const captureUrlDisplay = document.getElementById("capture-url");
const captureSaveBtn = document.getElementById("capture-save-btn");
const captureErrorText = document.getElementById("capture-error-text");
const captureSuccessLink = document.getElementById("capture-success-link");
const captureDuplicateLink = document.getElementById("capture-duplicate-link");
const captureRetryBtn = document.getElementById("capture-retry-btn");

// Store captured data for submission
let capturedUrl = "";
let capturedProvider = "";
let capturedCompanyDomain = null;

function showCaptureState(stateName) {
  Object.values(captureStates).forEach((el) => el.classList.add("hidden"));
  captureStates[stateName].classList.remove("hidden");
}

function getJobUrl(jobId) {
  // Use localhost for dev, production for prod
  const isLocal = captureUrlDisplay.textContent.includes("localhost");
  const base = isLocal ? "http://localhost:5174" : "https://melting.live";
  return `${base}/jobs/${jobId}`;
}

function initCapture() {
  // Check connection state
  chrome.runtime.sendMessage({ action: "getState" }, (response) => {
    if (chrome.runtime.lastError) {
      showCaptureState("notConnected");
      return;
    }

    if (response.connectionState !== "connected") {
      showCaptureState("notConnected");
      return;
    }

    // Connected — start extraction
    showCaptureState("extracting");

    chrome.runtime.sendMessage({ action: "captureInit" }, (initResponse) => {
      if (chrome.runtime.lastError || !initResponse?.success) {
        // Show empty form for manual entry
        captureTitleInput.value = "";
        captureCompanyInput.value = "";
        captureUrlDisplay.textContent = "";
        capturedUrl = "";
        capturedProvider = "";
        capturedCompanyDomain = null;
        showCaptureState("form");
        return;
      }

      const data = initResponse.data;
      captureTitleInput.value = data.title;
      captureCompanyInput.value = data.company;
      captureUrlDisplay.textContent = data.url;
      capturedUrl = data.url;
      capturedProvider = data.provider;
      capturedCompanyDomain = data.company_domain;

      showCaptureState("form");
    });
  });
}

// Save button
captureSaveBtn.addEventListener("click", () => {
  const title = captureTitleInput.value.trim();
  const company = captureCompanyInput.value.trim();

  // Client-side validation
  if (!title || !company) {
    captureErrorText.textContent = "Job title and company are required.";
    showCaptureState("error");
    return;
  }

  // Disable form during save
  captureSaveBtn.disabled = true;
  captureSaveBtn.textContent = "Saving...";
  captureTitleInput.disabled = true;
  captureCompanyInput.disabled = true;

  chrome.runtime.sendMessage(
    {
      action: "captureSubmit",
      title: title,
      company: company,
      company_domain: capturedCompanyDomain,
      url: capturedUrl,
      provider: capturedProvider,
    },
    (response) => {
      // Re-enable form
      captureSaveBtn.disabled = false;
      captureSaveBtn.textContent = "Save to Melting";
      captureTitleInput.disabled = false;
      captureCompanyInput.disabled = false;

      if (chrome.runtime.lastError) {
        captureErrorText.textContent = "Connection lost. Try again.";
        showCaptureState("error");
        return;
      }

      if (!response.success) {
        captureErrorText.textContent = response.error;
        showCaptureState("error");
        return;
      }

      const result = response.data;
      if (result.status === "duplicate") {
        captureDuplicateLink.href = getJobUrl(result.job.id);
        showCaptureState("duplicate");
      } else {
        captureSuccessLink.href = getJobUrl(result.job.id);
        showCaptureState("success");
      }
    }
  );
});

// Try Again button — go back to form state, preserve data
captureRetryBtn.addEventListener("click", () => {
  showCaptureState("form");
});
