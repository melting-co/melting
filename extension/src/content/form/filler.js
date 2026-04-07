/**
 * Form filling and submission.
 *
 * Fills form fields with provided values and submits forms.
 * Handles text inputs, selects, radios, checkboxes, file inputs,
 * button groups, and comboboxes across various ATS platforms.
 */

import {
  extractFormFields,
  findSubmitButton,
  getFieldType,
  isVisible,
  hasActiveClass,
  findVisibleClickTarget,
  dispatchMouseEvents,
  debugLog,
  findRadioLabel,
  COMBOBOX_OPEN_DELAY_MS,
} from './extractor.js';

// Delay (ms) after filling to detect conditional fields that appear via JS event handlers
const CONDITIONAL_FIELD_DETECT_DELAY_MS = 1500;

// Delay (ms) before starting to fill form (let React hydrate/settle)
const FILL_START_DELAY_MS = 400;

// ============================================================================
// Form Filling
// ============================================================================

/**
 * Fill form fields with provided values.
 *
 * @param {Array} fields - Array of field objects:
 *   - For text/select/radio/checkbox: {selector, value}
 *   - For button_group: {selector, value, type: "button_group"}
 *   - For combobox: {selector, value, type: "combobox"}
 *   - For file inputs: {selector, file_data, file_type, file_name}
 *   - For failed file fetches: {selector, file_error}
 *   - Optional type field overrides DOM-detected type (needed for custom components)
 * @returns {Object} - {success: bool, results: [{selector, success, error?}]}
 */
async function fillFormFields(fields) {
  // Initial delay to let React/framework hydrate and settle
  // This helps dropdowns be ready on the first fill attempt
  await new Promise((resolve) => setTimeout(resolve, FILL_START_DELAY_MS));

  // Snapshot current fields before filling — used to detect conditional fields
  // that appear after filling (e.g., "Other" text box after selecting "Other")
  // Skip combobox option extraction (true) since we only need field selectors for comparison
  const beforeFields = await extractFormFields(true);
  const beforeSelectors = new Set(beforeFields.map((f) => f.selector));

  const results = [];

  for (const field of fields) {
    const result = { selector: field.selector, success: false };

    try {
      // Try to find element - handle selectors with special chars like []
      let element = null;
      try {
        element = document.querySelector(field.selector);
      } catch (selectorError) {
        // Selector may have unescaped special chars (e.g., [] in Greenhouse IDs)
        // Try to extract and use the ID directly
        let extractedId = null;

        if (field.selector.startsWith("#")) {
          // #id format
          extractedId = field.selector.slice(1);
        } else {
          // [id='...'] or [id="..."] format - extract between quotes
          const quotedMatch = field.selector.match(/\[id=['"](.+?)['"]\]/);
          if (quotedMatch) {
            extractedId = quotedMatch[1];
          }
        }

        if (extractedId) {
          element = document.getElementById(extractedId);
          if (element) {
            debugLog(`Found element using getElementById for: ${field.selector}`);
          }
        }
        if (!element) {
          debugLog(`Invalid selector "${field.selector}": ${selectorError.message}`);
        }
      }
      if (!element) {
        result.error = "Element not found";
        results.push(result);
        continue;
      }

      // Use field.type if provided (for custom components like button_group,
      // combobox), otherwise detect from DOM element
      const inputType = field.type || getFieldType(element);

      // Handle button groups (Yes/No toggle buttons)
      if (inputType === "button_group") {
        const fillResult = await fillButtonGroup(element, field.value);
        result.success = fillResult.success;
        if (!fillResult.success) result.error = fillResult.error;
        results.push(result);
        continue;
      }

      // Handle comboboxes (searchable dropdowns)
      if (inputType === "combobox") {
        const fillResult = await fillCombobox(element, field.value);
        result.success = fillResult.success;
        if (!fillResult.success) result.error = fillResult.error;
        results.push(result);
        continue;
      }

      // Handle file inputs specially
      if (inputType === "file") {
        // Check for file_error from background script fetch failure
        if (field.file_error) {
          result.error = field.file_error;
          results.push(result);
          continue;
        }
        if (!field.file_data) {
          result.error = "File data required for file input";
          results.push(result);
          continue;
        }
        const fileResult = await fillFileInput(
          element,
          field.file_data,
          field.file_type || "application/pdf",
          field.file_name || "resume.pdf"
        );
        result.success = fileResult.success;
        if (!fileResult.success) {
          result.error = fileResult.error;
        }
        results.push(result);
        continue;
      }

      // Handle other input types
      // Pass field.label for radio/checkbox matching when values aren't unique
      const fillResult = fillInputByType(element, inputType, field.value, field.label);
      result.success = fillResult.success;
      if (!fillResult.success) {
        result.error = fillResult.error;
      }
      results.push(result);
    } catch (error) {
      result.error = error.message;
      results.push(result);
    }
  }

  const allSuccess = results.every((r) => r.success);

  // Wait for conditional fields to render after change events fired during fill.
  // Many forms show/hide fields via JS event handlers (e.g., selecting "Other"
  // reveals a text input, selecting "Yes" for sponsorship reveals visa type).
  await new Promise((resolve) => setTimeout(resolve, CONDITIONAL_FIELD_DETECT_DELAY_MS));

  // Re-extract and find any fields that appeared after filling
  // Skip combobox option extraction (true) since we only need field selectors for comparison
  const afterFields = await extractFormFields(true);
  const newFields = afterFields.filter((f) => !beforeSelectors.has(f.selector));

  const response = { success: allSuccess, results };
  if (newFields.length > 0) {
    debugLog(`Found ${newFields.length} new conditional fields after filling`);
    response.new_fields = newFields;
  }
  return response;
}

/**
 * Fill a file input using base64 data and DataTransfer.
 * The file is already fetched by the background script to avoid CORS issues.
 *
 * @param {HTMLInputElement} input - The file input element
 * @param {string} fileData - Base64 encoded file data
 * @param {string} fileType - MIME type (e.g., "application/pdf")
 * @param {string} fileName - Name for the file (e.g., "resume.pdf")
 */
async function fillFileInput(input, fileData, fileType, fileName) {
  try {
    debugLog(`Filling file input with: ${fileName} (${fileType})`);

    // Convert base64 to Blob
    const byteCharacters = atob(fileData);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: fileType });

    // Create File object
    const file = new File([blob], fileName, { type: fileType });

    const dataTransfer = new DataTransfer();
    dataTransfer.items.add(file);
    input.files = dataTransfer.files;

    // Dispatch events for React/Vue controlled components
    // Use both standard and React-specific event patterns
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));

    // Also try dispatching with the files property for frameworks that check it
    const changeEvent = new Event("change", { bubbles: true });
    Object.defineProperty(changeEvent, "target", {
      writable: false,
      value: { files: dataTransfer.files, value: input.value },
    });
    input.dispatchEvent(changeEvent);

    // Verify file was attached
    if (!input.files || input.files.length === 0) {
      debugLog(`Warning: File may not have attached to input`);
      return {
        success: false,
        error: `File attachment failed - input.files is empty after setting`,
      };
    }

    debugLog(`File input filled: ${fileName} (verified ${input.files.length} file(s))`);
    return { success: true };
  } catch (error) {
    console.error("[Melting] File fill error:", error);
    return { success: false, error: error.message };
  }
}

/**
 * Fill an input element based on its type.
 * @param {HTMLElement} input - The input element
 * @param {string} inputType - The type of input
 * @param {string} value - The value to fill
 * @param {string} fieldLabel - The field's label (used for radio matching when values aren't unique)
 */
function fillInputByType(input, inputType, value, fieldLabel) {
  try {
    switch (inputType) {
      case "text":
      case "email":
      case "tel":
      case "url":
      case "number":
      case "date":
      case "password":
        return fillTextInput(input, value);

      case "textarea":
        return fillTextInput(input, value);

      case "select":
        return fillSelect(input, value);

      case "radio":
        return fillRadio(input, value, fieldLabel);

      case "checkbox":
        return fillCheckbox(input, value);

      default:
        // Fallback: try to set value directly
        return fillTextInput(input, value);
    }
  } catch (error) {
    return { success: false, error: error.message };
  }
}

/**
 * Simulate a full user interaction lifecycle on an element.
 * Fires focus/focusin before the action and blur/focusout after.
 * This marks the field as "touched" in form libraries (Formik, React Hook Form, etc.)
 * so validation runs and the form recognizes the value on submit.
 */
function simulateInteraction(element, actionFn) {
  element.focus();
  element.dispatchEvent(new Event("focus", { bubbles: false }));
  element.dispatchEvent(new Event("focusin", { bubbles: true }));

  actionFn();

  element.dispatchEvent(new Event("blur", { bubbles: false }));
  element.dispatchEvent(new Event("focusout", { bubbles: true }));
}

/**
 * Fill a text-like input (text, email, tel, textarea, etc.)
 */
function fillTextInput(input, value) {
  // Set new value using native setter to work with React
  const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype,
    "value"
  )?.set;
  const nativeTextAreaValueSetter = Object.getOwnPropertyDescriptor(
    window.HTMLTextAreaElement.prototype,
    "value"
  )?.set;

  simulateInteraction(input, () => {
    // Clear existing value
    input.value = "";

    if (input.tagName === "TEXTAREA" && nativeTextAreaValueSetter) {
      nativeTextAreaValueSetter.call(input, value);
    } else if (nativeInputValueSetter) {
      nativeInputValueSetter.call(input, value);
    } else {
      input.value = value;
    }

    // Dispatch value-change events for React/Vue/Angular
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });

  return { success: true };
}

/**
 * Fill a select element.
 * Value can be the option value or option text.
 * Uses progressive matching: exact value -> case-insensitive value ->
 * exact text -> case-insensitive text -> partial text match.
 */
function fillSelect(select, value) {
  const valueLower = value.toLowerCase();
  const options = Array.from(select.options);

  // Strategy 1: Exact value match
  let option = options.find((opt) => opt.value === value);

  // Strategy 2: Case-insensitive value match
  if (!option) {
    option = options.find((opt) => opt.value.toLowerCase() === valueLower);
  }

  // Strategy 3: Exact text match
  if (!option) {
    option = options.find((opt) => opt.textContent.trim() === value);
  }

  // Strategy 4: Case-insensitive text match
  if (!option) {
    option = options.find(
      (opt) => opt.textContent.trim().toLowerCase() === valueLower
    );
  }

  // Strategy 5: Partial text match (value is substring of option text)
  if (!option) {
    option = options.find(
      (opt) =>
        opt.textContent.trim().toLowerCase().includes(valueLower) &&
        opt.value !== "" // Skip empty/placeholder options
    );
  }

  if (!option) {
    const available = options
      .filter((o) => o.value !== "")
      .map((o) => o.value || o.textContent.trim())
      .join(", ");
    return {
      success: false,
      error: `Option not found: "${value}". Available: [${available}]`,
    };
  }

  simulateInteraction(select, () => {
    select.value = option.value;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });

  return { success: true };
}

/**
 * Fill a radio button group.
 * Uses progressive matching:
 * 1. Field label match (most reliable when Claude provides the intended option as label)
 * 2. Value match (only if values are unique across options)
 * 3. Label text match (match value against radio labels)
 *
 * @param {HTMLInputElement} input - A radio input in the group
 * @param {string} value - The value to match (may be option value or label text)
 * @param {string} fieldLabel - The field's label from Claude's request (the intended option)
 */
function fillRadio(input, value, fieldLabel) {
  const name = input.name;
  if (!name) {
    // Single radio without name - just check it
    input.checked = true;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return { success: true };
  }

  const radios = Array.from(document.querySelectorAll(`input[name="${CSS.escape(name)}"]`));
  const valueLower = value.toLowerCase();

  // Build label cache for matching
  const radioLabels = radios.map((r) => ({
    radio: r,
    value: r.value,
    label: findRadioLabel(r) || "",
  }));

  let target = null;

  // Strategy 0: Match by field label (most reliable for Ashby-style forms)
  // Claude sends the intended option as the field's "label" property.
  // This handles cases where all radios have value="on".
  if (!target && fieldLabel) {
    const fieldLabelLower = fieldLabel.toLowerCase();
    target = radioLabels.find(
      (r) => r.label === fieldLabel || r.label.toLowerCase() === fieldLabelLower
    );
    if (target) {
      debugLog(`Radio matched by field label: "${fieldLabel}" -> "${target.label}"`);
    }
  }

  // Strategy 1: Exact value match (only if values are unique)
  if (!target) {
    const uniqueValues = new Set(radioLabels.map((r) => r.value));
    if (uniqueValues.size > 1) {
      // Values are unique, safe to match by value
      target = radioLabels.find((r) => r.value === value);
      if (target) {
        debugLog(`Radio matched by exact value: "${value}"`);
      }
    }
  }

  // Strategy 2: Case-insensitive value match (only if values are unique)
  if (!target) {
    const uniqueValues = new Set(radioLabels.map((r) => r.value.toLowerCase()));
    if (uniqueValues.size > 1) {
      target = radioLabels.find((r) => r.value.toLowerCase() === valueLower);
      if (target) {
        debugLog(`Radio matched by case-insensitive value: "${value}"`);
      }
    }
  }

  // Strategy 3: Exact label text match
  if (!target) {
    target = radioLabels.find((r) => r.label === value);
  }

  // Strategy 4: Case-insensitive label text match
  if (!target) {
    target = radioLabels.find((r) => r.label.toLowerCase() === valueLower);
  }

  // Strategy 5: Partial label text match (value is substring of label)
  if (!target) {
    target = radioLabels.find(
      (r) => r.label.toLowerCase().includes(valueLower) && r.value !== ""
    );
  }

  // Strategy 6: Partial value match (value is substring of radio value)
  if (!target) {
    target = radioLabels.find(
      (r) => r.value.toLowerCase().includes(valueLower) && r.value !== ""
    );
  }

  if (!target) {
    const available = radioLabels
      .map((r) => `${r.value} (${r.label})`)
      .join(", ");
    return {
      success: false,
      error: `Radio option not found: "${value}". Available: [${available}]`,
    };
  }

  // Click the radio to select it.
  // Priority order:
  // 1. Click the associated <label for="..."> element (most reliable for Ashby)
  // 2. Click the visible parent wrapper (for styled toggle buttons)
  // 3. Click the input directly as fallback
  let clicked = false;

  // Try clicking the label first (most reliable for Ashby forms)
  if (target.radio.id) {
    const labelEl = document.querySelector(`label[for="${CSS.escape(target.radio.id)}"]`);
    if (labelEl) {
      labelEl.click();
      clicked = true;
      debugLog(`Clicked label for radio: "${target.label}"`);
    }
  }

  // If no label, try the visible wrapper
  if (!clicked) {
    const clickTarget = findVisibleClickTarget(target.radio);
    clickTarget.click();
    debugLog(`Clicked wrapper for radio: "${target.label}"`);
  }

  // Ensure DOM state is correct (click may or may not have set .checked)
  if (!target.radio.checked) {
    target.radio.checked = true;
    target.radio.dispatchEvent(new Event("change", { bubbles: true }));
    target.radio.dispatchEvent(new Event("input", { bubbles: true }));
  }

  return { success: true };
}

/**
 * Fill a checkbox or checkbox group.
 *
 * For single checkboxes (standalone or terms agreement):
 *   - value: true/false, "true"/"false", "yes"/"no", "1"/"0"
 *
 * For multi-select checkbox groups (e.g., country selection):
 *   - value: array of values to check, e.g., ["US", "UK", "Canada"]
 *   - All checkboxes in the group with values in the array will be checked
 *   - All other checkboxes in the group will be unchecked
 */
function fillCheckbox(input, value) {
  // Handle array values for multi-select checkbox groups
  if (Array.isArray(value)) {
    return fillCheckboxGroup(input, value);
  }

  // Single checkbox: determine if should be checked
  const shouldCheck =
    value === true || value === "true" || value === "yes" || value === "1" || value === input.value;

  if (input.checked !== shouldCheck) {
    // Click the visible wrapper element (for styled toggle buttons / React components)
    const clickTarget = findVisibleClickTarget(input);
    clickTarget.click();

    // Verify state changed correctly (click may or may not have toggled .checked)
    if (input.checked !== shouldCheck) {
      input.checked = shouldCheck;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }

  return { success: true };
}

/**
 * Fill a multi-select checkbox group.
 * Checks all checkboxes whose labels match values in the provided array.
 *
 * @param {HTMLInputElement} input - One checkbox in the group (used to find siblings)
 * @param {string[]} values - Array of label texts to check (e.g., ["US", "UK", "Canada"])
 */
function fillCheckboxGroup(input, values) {
  const name = input.name;
  if (!name) {
    // Single checkbox without group - check if its label or value is in the array
    const label = findRadioLabel(input) || input.value;
    const shouldCheck =
      values.some((v) => v.toLowerCase() === label.toLowerCase()) ||
      values.includes(input.value);
    return fillSingleCheckbox(input, shouldCheck);
  }

  // Find all checkboxes in the group
  const checkboxes = document.querySelectorAll(`input[type="checkbox"][name="${CSS.escape(name)}"]`);

  // Normalize requested values to lowercase for case-insensitive matching
  const normalizedValues = values.map((v) => v.toLowerCase().trim());

  let checkedCount = 0;
  for (const checkbox of checkboxes) {
    // Get the label text for this checkbox (e.g., "Australia", "US")
    const labelText = findRadioLabel(checkbox) || "";
    const labelLower = labelText.toLowerCase().trim();

    // Also check by value in case the caller passed numeric IDs
    const valueLower = checkbox.value.toLowerCase().trim();

    // Match by label text (primary) or by value (fallback)
    const shouldCheck = normalizedValues.includes(labelLower) || normalizedValues.includes(valueLower);

    if (checkbox.checked !== shouldCheck) {
      // Try clicking the label first (most reliable)
      let clicked = false;
      if (checkbox.id) {
        const labelEl = document.querySelector(`label[for="${CSS.escape(checkbox.id)}"]`);
        if (labelEl) {
          labelEl.click();
          clicked = true;
        }
      }

      // Fallback to clicking the visible wrapper
      if (!clicked) {
        const clickTarget = findVisibleClickTarget(checkbox);
        clickTarget.click();
      }

      // Verify state changed
      if (checkbox.checked !== shouldCheck) {
        checkbox.checked = shouldCheck;
        checkbox.dispatchEvent(new Event("change", { bubbles: true }));
        checkbox.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }

    if (shouldCheck) {
      checkedCount++;
      debugLog(`Checkbox checked: "${labelText}" (value: ${checkbox.value})`);
    }
  }

  debugLog(`Checkbox group "${name}": checked ${checkedCount}/${values.length} requested values`);

  return { success: true, checkedCount };
}

/**
 * Fill a single checkbox (helper for fillCheckboxGroup).
 */
function fillSingleCheckbox(input, shouldCheck) {
  if (input.checked !== shouldCheck) {
    const clickTarget = findVisibleClickTarget(input);
    clickTarget.click();

    if (input.checked !== shouldCheck) {
      input.checked = shouldCheck;
      input.dispatchEvent(new Event("change", { bubbles: true }));
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }
  return { success: true };
}

/**
 * Fill a button toggle group by clicking the matching button.
 * Used for Yes/No questions and similar toggle groups in modern ATS forms.
 *
 * @param {HTMLElement} container - The parent element containing the button group
 * @param {string} value - The button text to select (e.g., "Yes", "No")
 */
async function fillButtonGroup(container, value) {
  const buttons = Array.from(container.querySelectorAll("button"));
  if (buttons.length === 0) {
    return { success: false, error: "No buttons found in group" };
  }

  const valueLower = value.toLowerCase().trim();

  // Strategy 1: Exact text match
  let target = buttons.find((btn) => btn.textContent.trim() === value);

  // Strategy 2: Case-insensitive text match
  if (!target) {
    target = buttons.find((btn) => btn.textContent.trim().toLowerCase() === valueLower);
  }

  // Strategy 3: Partial text match
  if (!target) {
    target = buttons.find((btn) => btn.textContent.trim().toLowerCase().includes(valueLower));
  }

  if (!target) {
    const available = buttons.map((b) => b.textContent.trim()).join(", ");
    return {
      success: false,
      error: `Option not found: "${value}". Available: [${available}]`,
    };
  }

  target.click();

  // Wait briefly for React/framework state updates before verifying
  await new Promise((resolve) => setTimeout(resolve, 100));

  // Verify click had effect via common state indicators (handles CSS module classes)
  const pressed =
    target.getAttribute("aria-pressed") === "true" ||
    target.getAttribute("aria-checked") === "true" ||
    target.getAttribute("data-state") === "on" ||
    hasActiveClass(target);

  if (!pressed) {
    // Click didn't visibly take effect - log warning but still return success
    // since the click was dispatched (verification is best-effort)
    debugLog(`Warning: button group click may not have taken effect for "${value}"`);
  }

  return { success: true };
}

/**
 * Fill a custom combobox (searchable dropdown) by typing and selecting from results.
 * Used for location pickers, custom dropdowns, etc. in modern ATS forms.
 *
 * The element may be an <input role="combobox"> or a <div role="combobox">
 * that contains an <input>. Types the value to trigger search, waits for
 * dropdown options, then clicks the best match.
 *
 * @param {HTMLElement} element - The combobox element (input or container)
 * @param {string} value - The text to type/select
 */
async function fillCombobox(element, value) {
  // Find the actual input to type into
  let input = element;
  if (element.tagName !== "INPUT") {
    input = element.querySelector("input") || element;
  }

  // Dispatch mouse events with coordinates to open React Select dropdowns
  // Simple focus() doesn't trigger React's event handlers
  dispatchMouseEvents(input);

  // Wait for dropdown to open and aria-controls to be set
  await new Promise((resolve) => setTimeout(resolve, COMBOBOX_OPEN_DELAY_MS));

  // Type the value using native setter (works with React)
  const nativeSetter = Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype,
    "value"
  )?.set;

  if (input.tagName === "INPUT" && nativeSetter) {
    nativeSetter.call(input, "");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    // Short pause before typing the value
    await new Promise((resolve) => setTimeout(resolve, 100));
    nativeSetter.call(input, value);
  } else {
    input.value = value;
  }
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));

  // Poll for dropdown options (API-backed comboboxes like country search can take 1-2s)
  const POLL_INTERVAL_MS = 200;
  const MAX_POLL_ATTEMPTS = 10; // 2 seconds max
  const valueLower = value.toLowerCase().trim();

  for (let attempt = 0; attempt < MAX_POLL_ATTEMPTS; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));

    // Find dropdown options using ARIA relationships
    const listboxId =
      element.getAttribute("aria-owns") ||
      element.getAttribute("aria-controls") ||
      input.getAttribute("aria-owns") ||
      input.getAttribute("aria-controls");

    let listbox = listboxId ? document.getElementById(listboxId) : null;

    // Fallback: find visible listbox in the document
    if (!listbox) {
      const listboxes = document.querySelectorAll('[role="listbox"]');
      for (const lb of listboxes) {
        if (lb.offsetParent !== null) {
          listbox = lb;
          break;
        }
      }
    }

    if (listbox) {
      const options = Array.from(listbox.querySelectorAll('[role="option"]'));
      if (options.length > 0) {
        // Exact text match
        let match = options.find(
          (opt) => opt.textContent.trim().toLowerCase() === valueLower
        );

        // Partial match (value is substring of option text)
        if (!match) {
          match = options.find((opt) =>
            opt.textContent.trim().toLowerCase().includes(valueLower)
          );
        }

        // First option (common for location autocomplete where first result is best)
        if (!match && options.length > 0) {
          match = options[0];
        }

        if (match) {
          match.click();
          debugLog(`Combobox option clicked: "${match.textContent.trim()}" (attempt ${attempt + 1})`);
          return { success: true };
        }
      }
    }
  }

  // No listbox found or no matching option - close dropdown with Escape
  input.dispatchEvent(
    new KeyboardEvent("keydown", { key: "Escape", code: "Escape", bubbles: true })
  );
  input.blur();

  // The typed value may still be accepted by some forms (many autocomplete
  // inputs accept freeform text), so return success with warning rather than
  // failing - this matches fillButtonGroup's approach of best-effort verification
  debugLog(
    `Warning: combobox dropdown option not clicked for "${value}" - typed value may still be accepted`
  );
  return { success: true };
}

// ============================================================================
// Form Submission
// ============================================================================

/**
 * Submit the form by clicking the submit button.
 * Detects success/failure by watching for:
 * - URL change (navigation to confirmation page)
 * - Success message appearing in DOM
 * - Error message appearing in DOM
 *
 * @returns {Object} - {success: bool, confirmation_url?: string, error?: string}
 */
async function submitForm() {
  const submitButton = findSubmitButton();

  if (!submitButton) {
    return {
      success: false,
      error: "Submit button not found",
    };
  }

  debugLog(`Clicking submit button: ${submitButton.text}`);

  // Capture initial state
  const initialUrl = window.location.href;

  // Click the submit button
  const buttonElement = document.querySelector(submitButton.selector);
  if (!buttonElement) {
    return {
      success: false,
      error: "Submit button element not found",
    };
  }

  buttonElement.click();

  // Wait for outcome with 5 second timeout
  const result = await detectSubmitOutcome(initialUrl, 5000);

  return result;
}

/**
 * Detect submission outcome by watching for URL changes or DOM messages.
 *
 * @param {string} initialUrl - URL before submission
 * @param {number} timeout - Max time to wait in ms
 * @returns {Object} - {success: bool, confirmation_url?: string, error?: string}
 */
function detectSubmitOutcome(initialUrl, timeout = 5000) {
  // Capture initial form state for comparison
  const initialFormCount = document.querySelectorAll("form").length;
  const initialInputCount = document.querySelectorAll("input, select, textarea").length;
  const submitButton = findSubmitButton();

  return new Promise((resolve) => {
    let resolved = false;

    const cleanup = () => {
      if (!resolved) {
        resolved = true;
        observer.disconnect();
        clearInterval(checkInterval);
        clearTimeout(timeoutId);
      }
    };

    // Watch for URL changes (navigation to confirmation page)
    const checkInterval = setInterval(() => {
      if (window.location.href !== initialUrl) {
        debugLog(`URL changed to: ${window.location.href}`);
        cleanup();
        resolve({
          success: true,
          confirmation_url: window.location.href,
        });
      }
    }, 100);

    // Watch for success/error messages in DOM
    const observer = new MutationObserver(() => {
      // Check for success indicators
      const successIndicators = [
        // Common success message patterns
        '[class*="success"]',
        '[class*="thank"]',
        '[class*="confirmation"]',
        '[class*="complete"]',
        '[data-testid*="success"]',
        '[role="alert"][class*="success"]',
      ];

      for (const selector of successIndicators) {
        try {
          const elements = document.querySelectorAll(selector);
          for (const element of elements) {
            if (element && isVisible(element)) {
              const text = element.textContent.toLowerCase();
              if (
                text.includes("thank") ||
                text.includes("success") ||
                text.includes("submitted") ||
                text.includes("received") ||
                text.includes("we got your") ||
                text.includes("application complete")
              ) {
                debugLog(`Success message detected: ${text.slice(0, 100)}`);
                cleanup();
                resolve({
                  success: true,
                  confirmation_url: window.location.href,
                });
                return;
              }
            }
          }
        } catch (e) {
          // Ignore selector errors
        }
      }

      // Check for error indicators
      const errorIndicators = [
        '[class*="error"]:not([class*="no-error"])',
        '[class*="invalid"]',
        '[role="alert"]:not([class*="success"])',
        '[data-testid*="error"]',
        '.field-error',
        '.validation-error',
      ];

      for (const selector of errorIndicators) {
        try {
          const element = document.querySelector(selector);
          if (element && isVisible(element)) {
            const text = element.textContent.trim();
            // Only treat as error if it has meaningful error text
            if (text.length > 5 && text.length < 500) {
              debugLog(`Error message detected: ${text.slice(0, 100)}`);
              cleanup();
              resolve({
                success: false,
                error: text.slice(0, 200),
              });
              return;
            }
          }
        } catch (e) {
          // Ignore selector errors
        }
      }
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["class", "style"],
    });

    // Timeout - check for indirect success indicators
    const timeoutId = setTimeout(() => {
      debugLog("Submit outcome timeout - checking final state");
      cleanup();

      // Check if URL changed
      if (window.location.href !== initialUrl) {
        resolve({
          success: true,
          confirmation_url: window.location.href,
        });
        return;
      }

      // Check for visible errors first
      const visibleErrors = document.querySelectorAll(
        '[class*="error"]:not([class*="no-error"]), [role="alert"], .invalid-feedback:not(:empty)'
      );
      for (const el of visibleErrors) {
        if (isVisible(el)) {
          const text = el.textContent.trim();
          if (text.length > 5 && text.length < 500) {
            resolve({
              success: false,
              error: text.slice(0, 200),
            });
            return;
          }
        }
      }

      // Check for indirect success indicators:
      // 1. Form disappeared or significantly changed
      const currentFormCount = document.querySelectorAll("form").length;
      const currentInputCount = document.querySelectorAll("input, select, textarea").length;

      if (currentFormCount < initialFormCount || currentInputCount < initialInputCount * 0.5) {
        debugLog("Form appears to have disappeared - assuming success");
        resolve({
          success: true,
          confirmation_url: window.location.href,
        });
        return;
      }

      // 2. Submit button is now disabled or hidden
      if (submitButton) {
        const btn = document.querySelector(submitButton.selector);
        if (btn) {
          const isDisabled = btn.disabled || btn.getAttribute("disabled") !== null;
          const isHidden = !isVisible(btn);
          if (isDisabled || isHidden) {
            debugLog("Submit button is now disabled/hidden - assuming success");
            resolve({
              success: true,
              confirmation_url: window.location.href,
            });
            return;
          }
        }
      }

      // 3. Look for any text containing "thank" or "submitted" in the page
      const pageText = document.body.innerText.toLowerCase();
      if (
        pageText.includes("thank you for applying") ||
        pageText.includes("application submitted") ||
        pageText.includes("application received") ||
        pageText.includes("we've received your application") ||
        pageText.includes("your application has been submitted")
      ) {
        debugLog("Found success text in page body");
        resolve({
          success: true,
          confirmation_url: window.location.href,
        });
        return;
      }

      // No clear outcome - report as uncertain
      resolve({
        success: false,
        error: "Could not determine submission outcome. Please check the page.",
      });
    }, timeout);
  });
}

export { fillFormFields, submitForm };
