/**
 * Melting Extension - Main World Script
 *
 * This script runs in the MAIN world (same as page scripts) to expose
 * test functions to the devtools console. It communicates with the
 * isolated content script via window.postMessage.
 */

// Guard against double-injection (all_frames: true in MAIN world)
if (!window.__melting) {

const DEBUG = false;

window.__melting = {
  extractJobData: function () {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_extract_job_data", id }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_extract_job_data_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 10000);
    });
  },

  extractFormFields: function () {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_extract_fields", id }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_extract_fields_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      // Timeout after 10s
      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 10000);
    });
  },

  findApplicationForm: function () {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_find_form", id }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_find_form_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 30000);
    });
  },

  findApplyButton: function () {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_find_apply_button", id }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_find_apply_button_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 10000);
    });
  },

  findSubmitButton: function () {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_find_submit_button", id }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_find_submit_button_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 10000);
    });
  },

  /**
   * Fill form fields with provided values.
   * @param {Array} fields - Array of {selector, value} or {selector, file_url, file_name}
   * @example
   * await __melting.fillFormFields([
   *   {selector: "#first_name", value: "John"},
   *   {selector: "#email", value: "john@example.com"}
   * ])
   */
  fillFormFields: function (fields) {
    return new Promise((resolve) => {
      const id = Math.random().toString(36).slice(2);
      window.postMessage({ type: "__melting_fill_fields", id, fields }, "*");

      function handler(event) {
        if (event.data?.type === "__melting_fill_fields_result" && event.data?.id === id) {
          window.removeEventListener("message", handler);
          resolve(event.data.result);
        }
      }
      window.addEventListener("message", handler);

      setTimeout(() => {
        window.removeEventListener("message", handler);
        resolve({ error: "Timeout waiting for response" });
      }, 30000);
    });
  },
};

// Test functions are available via window.__melting in the console
}
