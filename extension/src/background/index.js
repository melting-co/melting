import { connect } from './connection.js';
import { onMessage } from './messages.js';
import { handleExtractForm, handleFillForm, handleSubmitForm } from './form-ops.js';

// Clear stale filled-job state when user switches tabs or navigates
chrome.tabs.onActivated.addListener(() => {
  chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
});
chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.url) {
    chrome.storage.local.remove(["filledJobId", "filledJobTitle", "filledCompanyName"]);
  }
});

// Register unified message handler
chrome.runtime.onMessage.addListener(onMessage);

// Initialize on service worker start
connect();

// Expose for devtools testing (ES modules are scoped)
self.handleExtractForm = handleExtractForm;
self.handleFillForm = handleFillForm;
self.handleSubmitForm = handleSubmitForm;
