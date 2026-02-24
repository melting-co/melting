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
const autoFillSection = document.getElementById("auto-fill-section");
const checkAutofillBtn = document.getElementById("check-autofill-btn");
const markAppliedBtn = document.getElementById("mark-applied-btn");
const autofillStatus = document.getElementById("autofill-status");

let currentTab = null;
let filledJobId = null;

/**
 * Restore filledJobId from chrome.storage on popup open.
 */
function restoreFilledJobState() {
  chrome.storage.local.get(
    ["filledJobId", "filledJobTitle", "filledCompanyName"],
    (result) => {
      if (result.filledJobId) {
        filledJobId = result.filledJobId;
        markAppliedBtn.classList.remove("hidden");
        if (result.filledJobTitle && result.filledCompanyName) {
          autofillStatus.textContent = `Filled application for ${result.filledJobTitle} at ${result.filledCompanyName}`;
          autofillStatus.className = "success";
        }
      }
    }
  );
}

/**
 * Update the UI based on connection state.
 */
function updateUI(state, email) {
  // Reset all sections
  userInfo.classList.add("hidden");
  loginPrompt.classList.add("hidden");
  errorMessage.classList.add("hidden");
  autoFillSection.classList.add("hidden");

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
      // Show auto-fill section if on a valid page
      updateAutoFillSection();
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
 * Update auto-fill section visibility based on current tab.
 */
async function updateAutoFillSection() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    currentTab = tab;

    if (tab?.url && !tab.url.startsWith("chrome://") && !tab.url.startsWith("about:")) {
      autoFillSection.classList.remove("hidden");
    }
  } catch (error) {
    console.error("Error getting current tab:", error);
  }
}

/**
 * Handle check & auto-fill button click.
 */
async function handleCheckAndFill() {
  if (!currentTab?.url) {
    autofillStatus.textContent = "No valid page detected";
    autofillStatus.className = "error";
    return;
  }

  // Clear stale filled state from previous fill attempts
  chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
  filledJobId = null;
  markAppliedBtn.classList.add("hidden");

  checkAutofillBtn.disabled = true;
  checkAutofillBtn.textContent = "Checking...";
  autofillStatus.textContent = "";
  autofillStatus.className = "";

  try {
    const result = await chrome.runtime.sendMessage({
      type: "check_and_fill_draft",
      url: currentTab.url,
      tabId: currentTab.id,
    });

    if (result.success) {
      autofillStatus.textContent = `Filled application for ${result.job_title} at ${result.company_name}`;
      autofillStatus.className = "success";
      if (result.job_id) {
        filledJobId = result.job_id;
        markAppliedBtn.classList.remove("hidden");
        chrome.storage.local.set({
          filledJobId: result.job_id,
          filledJobTitle: result.job_title,
          filledCompanyName: result.company_name,
        });
      }
    } else if (result.no_draft) {
      autofillStatus.textContent = "No saved application found. Use AI assistant to fill this form.";
      autofillStatus.className = "info";
    } else {
      autofillStatus.textContent = result.error || "Failed to fill form";
      autofillStatus.className = "error";
    }
  } catch (error) {
    autofillStatus.textContent = "Error: " + error.message;
    autofillStatus.className = "error";
  } finally {
    checkAutofillBtn.disabled = false;
    checkAutofillBtn.textContent = "Check & Auto-Fill";
  }
}

checkAutofillBtn.addEventListener("click", handleCheckAndFill);

markAppliedBtn.addEventListener("click", async () => {
  if (!filledJobId) return;

  markAppliedBtn.disabled = true;
  markAppliedBtn.textContent = "Marking...";

  try {
    const result = await chrome.runtime.sendMessage({
      type: "mark_as_applied",
      job_id: filledJobId,
    });

    if (result?.success) {
      markAppliedBtn.textContent = "Marked!";
      markAppliedBtn.classList.add("saved");
      autofillStatus.textContent = "Job marked as applied";
      autofillStatus.className = "success";
      chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
    } else {
      markAppliedBtn.textContent = "Mark as Applied";
      markAppliedBtn.disabled = false;
      autofillStatus.textContent = result?.error || "Failed to mark as applied";
      autofillStatus.className = "error";
    }
  } catch (error) {
    markAppliedBtn.textContent = "Mark as Applied";
    markAppliedBtn.disabled = false;
    autofillStatus.textContent = "Error: " + error.message;
    autofillStatus.className = "error";
  }
});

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
    devPortInput.style.borderColor = "#ef4444";
    return;
  }

  devPortInput.style.borderColor = "#ddd";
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
restoreFilledJobState();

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
