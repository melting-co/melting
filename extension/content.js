/**
 * Melting Extension Content Script
 *
 * Handles form detection and extraction on job application pages.
 * Runs in the context of web pages matched by manifest.json content_scripts.
 */

// Debug logging - set to true during development
const DEBUG = false;

// Delay (ms) after filling to detect conditional fields that appear via JS event handlers
const CONDITIONAL_FIELD_DETECT_DELAY_MS = 800;

function debugLog(...args) {
  if (DEBUG) console.log("[Melting]", ...args);
}

debugLog("Content script loaded on:", window.location.href);

// ============================================================================
// Form Field Extraction
// ============================================================================

/**
 * Extract all form fields from the page.
 * Returns every input/select/textarea found in forms, with full context.
 *
 * Uses top-down semantic label matching to handle modern ATS forms where:
 * - File inputs are hidden inside styled dropzones
 * - Radio button questions are far from the actual inputs
 * - Multiple identical inputs are only distinguishable by visual proximity to labels
 */
function extractFormFields() {
  const fields = [];

  // Find all forms on the page
  const forms = document.querySelectorAll("form");
  if (forms.length === 0) {
    // Some pages have inputs outside <form> tags
    return extractFieldsFromContainer(document.body);
  }

  // Extract from all forms (some pages have multiple form sections)
  for (const form of forms) {
    fields.push(...extractFieldsFromContainer(form));
  }

  // Also extract from document.body to catch inputs outside <form> tags
  // (common in modern SPAs like Ashby, Greenhouse, etc.)
  const bodyFields = extractFieldsFromContainer(document.body);
  fields.push(...bodyFields);

  // Deduplicate by selector (in case same field is in multiple forms or body)
  const seen = new Set();
  return fields.filter((field) => {
    if (seen.has(field.selector)) return false;
    seen.add(field.selector);
    return true;
  });
}

// ============================================================================
// Top-Down Semantic Label Matching
// ============================================================================

/**
 * Find all potential label candidates in a container.
 * Labels are typically short text elements that precede form inputs.
 */
function findLabelCandidates(container) {
  const candidates = [];

  // Find text-containing elements that look like labels
  const textElements = container.querySelectorAll(
    "label, span, div, p, legend, h1, h2, h3, h4, h5, h6, dt, th"
  );

  for (const el of textElements) {
    // Skip if inside input elements or buttons
    if (el.closest("input, select, textarea, button")) continue;

    // Skip if not visible
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;

    // Check computed style for visibility
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") {
      continue;
    }

    // Get direct text content (prefer direct text, fall back to innerText)
    let text = getDirectText(el).trim();
    if (!text) {
      // For elements like <label><span>Name</span></label>, get innerText
      text = el.innerText?.trim() || "";
    }

    // Skip if too long or too short
    if (text.length > 100 || text.length < 1) continue;

    // Skip if it's just punctuation or symbols (e.g., lone asterisks for required markers)
    if (/^[*:.,;!?·•\-–—\s]+$/.test(text.trim())) continue;

    // Skip if it looks like a button or option value
    if (el.tagName.toLowerCase() === "button") continue;
    if (el.closest('button, [role="option"], [role="button"]')) continue;

    // Skip common button/action text that shouldn't be labels
    const lowerText = text.toLowerCase().trim();
    if (
      /^(attach|upload|browse|choose file|select file|drop|drag|add|remove|delete|clear)$/i.test(
        lowerText
      )
    ) {
      continue;
    }

    candidates.push({
      element: el,
      text: text,
      rect: rect,
      // Check if it ends with * or : (common label patterns)
      hasMarker: /[*:]$/.test(text.trim()),
      isLabelElement: el.tagName.toLowerCase() === "label",
    });
  }

  return candidates;
}

/**
 * Get direct text content of an element, excluding child elements.
 */
function getDirectText(el) {
  let text = "";
  for (const node of el.childNodes) {
    if (node.nodeType === Node.TEXT_NODE) {
      text += node.textContent;
    }
  }
  return text;
}

/**
 * Find the visible bounding box for an input element.
 * For hidden inputs (like file inputs in styled dropzones), find the visible wrapper.
 */
function getInputVisibleRect(input) {
  const inputRect = input.getBoundingClientRect();

  // If the input itself is visible, use its rect
  if (inputRect.width > 0 && inputRect.height > 0) {
    return inputRect;
  }

  // For hidden inputs, find the nearest visible parent
  let parent = input.parentElement;
  for (let i = 0; i < 10 && parent; i++) {
    const rect = parent.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      const style = window.getComputedStyle(parent);
      if (style.display !== "none" && style.visibility !== "hidden") {
        return rect;
      }
    }
    parent = parent.parentElement;
  }

  return inputRect; // Fallback to input's rect
}

/**
 * Calculate proximity score between a label and an input.
 * Higher score = better match.
 */
function calculateProximityScore(labelInfo, inputRect, input) {
  const labelRect = labelInfo.rect;

  // Calculate visual distance (edge to edge, not center to center)
  // This better captures the "nearest label" concept
  const dx = Math.max(0, labelRect.left - inputRect.right, inputRect.left - labelRect.right);
  const dy = Math.max(0, labelRect.top - inputRect.bottom, inputRect.top - labelRect.bottom);
  const distance = Math.sqrt(dx * dx + dy * dy);

  // Score components
  let score = 0;

  // 1. Visual proximity (closer = higher score, max 100 points)
  // Distance of 0 = 100 points, distance of 500px = 0 points
  const proximityScore = Math.max(0, 100 - distance / 5);
  score += proximityScore;

  // 2. Bonus for label being above or to the left of input (common patterns)
  const labelCenterY = labelRect.top + labelRect.height / 2;
  const inputCenterY = inputRect.top + inputRect.height / 2;

  if (labelRect.bottom <= inputRect.top + 5) {
    score += 25; // Label is above input (most common)
  } else if (
    labelRect.right <= inputRect.left + 5 &&
    Math.abs(labelCenterY - inputCenterY) < 30
  ) {
    score += 20; // Label is to the left, same row
  }

  // 3. Strong bonus for explicit label association
  if (labelInfo.isLabelElement) {
    const forAttr = labelInfo.element.getAttribute("for");
    if (forAttr && input.id && forAttr === input.id) {
      score += 200; // Definitive match via for attribute
    }
    score += 5; // Small bonus for being a <label> element
  }

  // 4. Bonus for having required marker (* or :)
  if (labelInfo.hasMarker) {
    score += 5;
  }

  // 5. Same container/section bonus
  const labelContainer = labelInfo.element.closest(
    "fieldset, section, [role='group'], .form-group, .field-container, .form-field, .field"
  );
  const inputContainer = input.closest(
    "fieldset, section, [role='group'], .form-group, .field-container, .form-field, .field"
  );
  if (labelContainer && inputContainer && labelContainer === inputContainer) {
    score += 20;
  }

  // 6. Bonus if label is in same vertical column (for grid layouts)
  const labelCenterX = labelRect.left + labelRect.width / 2;
  const inputCenterX = inputRect.left + inputRect.width / 2;
  if (Math.abs(labelCenterX - inputCenterX) < 50) {
    score += 10; // Same column
  }

  // 7. Penalty for label being below or far to the right of input
  if (labelRect.top > inputRect.bottom + 10) {
    score -= 40; // Label below input is unusual
  }
  if (labelRect.left > inputRect.right + 100) {
    score -= 30; // Label far to the right is unusual
  }

  // 8. Penalty for labels that are very far away
  if (distance > 300) {
    score -= 20;
  }

  return score;
}

/**
 * Match inputs to labels using top-down semantic matching.
 * Returns a Map of input element -> label text.
 *
 * This approach works top-down: first find all labels, then match each input
 * to the most appropriate label using visual proximity and DOM structure.
 */
function matchInputsToLabels(container) {
  const labels = findLabelCandidates(container);
  const inputs = container.querySelectorAll("input, select, textarea");
  const matches = new Map();
  const usedLabels = new Set(); // Track labels already assigned to avoid duplicates

  // Collect all inputs with their visible rects
  const inputsWithRects = [];
  for (const input of inputs) {
    // Skip hidden/submit inputs
    if (input.type === "hidden" || input.type === "submit" || input.type === "button") {
      continue;
    }
    if (!isInputFunctional(input)) {
      continue;
    }
    inputsWithRects.push({
      input,
      rect: getInputVisibleRect(input),
    });
  }

  // Score all input-label pairs
  const scoredPairs = [];
  for (const { input, rect } of inputsWithRects) {
    for (const labelInfo of labels) {
      const score = calculateProximityScore(labelInfo, rect, input);
      scoredPairs.push({ input, labelInfo, score });
    }
  }

  // Sort by score descending (best matches first)
  scoredPairs.sort((a, b) => b.score - a.score);

  // Greedy assignment: assign best available label to each input
  for (const { input, labelInfo, score } of scoredPairs) {
    // Skip if this input already has a label or this label is used
    if (matches.has(input)) continue;
    if (usedLabels.has(labelInfo)) continue;

    // Only accept matches with positive scores
    if (score > 0) {
      matches.set(input, labelInfo.text);
      usedLabels.add(labelInfo);
    }
  }

  return matches;
}

/**
 * Extract fields from a container element.
 * Returns simplified field objects with context for Claude to interpret.
 *
 * Uses top-down semantic matching to assign labels to inputs based on
 * visual proximity, which handles modern ATS forms with styled components.
 */
function extractFieldsFromContainer(container) {
  const fields = [];
  const inputs = container.querySelectorAll("input, select, textarea");
  const processedGroups = new Set(); // Track radio/checkbox groups we've already processed

  // Use top-down matching to find labels for all inputs
  const labelMatches = matchInputsToLabels(container);

  for (const input of inputs) {
    // Skip hidden inputs, submit buttons, and invisible elements
    if (input.type === "hidden" || input.type === "submit" || input.type === "button") {
      continue;
    }

    // Skip elements that aren't functional (not visible and no visible wrapper)
    if (!isInputFunctional(input)) {
      continue;
    }

    const fieldType = getFieldType(input);

    // For radio/checkbox groups, only add once per group
    if ((fieldType === "radio" || fieldType === "checkbox") && input.name) {
      const groupKey = `${fieldType}:${input.name}`;
      if (processedGroups.has(groupKey)) {
        continue;
      }
      processedGroups.add(groupKey);
    }

    // Get label: prioritize explicit associations, then use proximity matching
    // Explicit associations (for=, aria-label) are more reliable than visual proximity
    let label = getExplicitLabel(input);
    if (!label) {
      // Fall back to top-down proximity matching
      label = labelMatches.get(input);
    }

    const field = {
      selector: getSelector(input),
      type: fieldType,
      id: input.id || null,
      value: getCurrentValue(input),
      label: label,
      context: getContext(input),
    };

    // For select/radio/checkbox, include options
    if (fieldType === "select") {
      field.options = getSelectOptions(input);
    } else if (fieldType === "radio" || fieldType === "checkbox") {
      field.options = getRadioCheckboxOptions(input);
    }

    fields.push(field);
  }

  // Extract button toggle groups (Yes/No questions using plain <button> elements)
  const buttonGroups = extractButtonGroups(container);
  fields.push(...buttonGroups);

  // Extract non-input comboboxes (<div role="combobox"> searchable dropdowns)
  const comboboxFields = extractNonInputComboboxes(container, labelMatches);
  fields.push(...comboboxFields);

  return fields;
}

/**
 * Get the normalized field type.
 */
function getFieldType(input) {
  // Check for combobox role (custom searchable dropdowns in Ashby, etc.)
  if (input.getAttribute("role") === "combobox") return "combobox";

  if (input.tagName === "SELECT") return "select";
  if (input.tagName === "TEXTAREA") return "textarea";

  const type = input.type?.toLowerCase() || "text";

  // Normalize common types
  if (["text", "email", "tel", "url", "number", "date", "file", "password"].includes(type)) {
    return type;
  }
  if (type === "radio") return "radio";
  if (type === "checkbox") return "checkbox";

  return "text"; // Default
}

/**
 * Get explicit label associations for an input.
 * Used as a fallback when top-down matching doesn't find a label.
 * Only checks explicit associations (for=, aria-label, aria-labelledby).
 */
function getExplicitLabel(input) {
  // 1. Check for explicit <label for="id">
  if (input.id) {
    const label = document.querySelector(`label[for="${CSS.escape(input.id)}"]`);
    if (label) {
      const text = label.textContent.trim().replace(/\s+/g, " ");
      // Skip if label text looks like button text (Greenhouse uses <label for="resume">Attach</label>)
      if (text && !isButtonLikeText(text)) {
        return text;
      }
    }
  }

  // 2. Check for parent <label>
  const parentLabel = input.closest("label");
  if (parentLabel) {
    // Get text excluding the input itself
    const clone = parentLabel.cloneNode(true);
    clone.querySelectorAll("input, select, textarea").forEach((el) => el.remove());
    const text = clone.textContent.trim().replace(/\s+/g, " ");

    // Skip if parent label text looks like button text (common in file upload wrappers)
    if (text && !isButtonLikeText(text)) {
      return text;
    }
  }

  // 3. Check aria-label
  const ariaLabel = input.getAttribute("aria-label");
  if (ariaLabel && !isButtonLikeText(ariaLabel)) {
    return ariaLabel.trim();
  }

  // 4. Check aria-labelledby
  const labelledBy = input.getAttribute("aria-labelledby");
  if (labelledBy) {
    const labelEl = document.getElementById(labelledBy);
    if (labelEl) {
      const text = labelEl.textContent.trim().replace(/\s+/g, " ");
      if (text && !isButtonLikeText(text)) {
        return text;
      }
    }
  }

  return null;
}

/**
 * Check if text looks like button/action text rather than a field label.
 * Handles cases like "Attach Dropbox Google Drive" which starts with button text.
 */
function isButtonLikeText(text) {
  const lower = text.toLowerCase().trim();
  // Check if text starts with common button/action words
  // This catches "Attach Dropbox Google Drive..." type patterns
  return /^(attach|upload|browse|choose|select|drop|drag|add|remove|delete|clear|submit|cancel|save|ok|close)\b/i.test(lower);
}

/**
 * Get context for an input by finding the question/section text.
 * Used for radio/checkbox (question text) and file inputs (section heading).
 * For text inputs, label + placeholder is sufficient.
 *
 * Uses visual proximity to find the question text for radio/checkbox groups,
 * which may be several DOM levels away from the actual inputs.
 */
function getContext(input) {
  // Capture context for radio/checkbox (question) and file inputs (section heading)
  // For text inputs, label + placeholder provides enough info
  const needsContext =
    input.type === "radio" || input.type === "checkbox" || input.type === "file";

  if (!needsContext) {
    return null;
  }

  // For radio/checkbox, find the question text using visual proximity
  if (input.type === "radio" || input.type === "checkbox") {
    const questionText = findQuestionTextForRadioCheckbox(input);
    if (questionText) {
      return questionText;
    }
  }

  // Fallback: Walk up the DOM tree to find the question/section container
  let container = input.parentElement;
  let depth = 0;
  const maxDepth = 10;

  while (container && container !== document.body && depth < maxDepth) {
    const text = (container.innerText || "").trim();
    // Keep going until we find substantial text (more than just option values or button text)
    const wordCount = text.split(/\s+/).length;
    if (wordCount > 6) {
      break;
    }
    container = container.parentElement;
    depth++;
  }

  if (!container) return null;

  const text = container.innerText || "";
  return text.slice(0, 300).replace(/\s+/g, " ").trim();
}

/**
 * Find the question text for a radio/checkbox input using visual proximity.
 * Questions are typically above the options and may be in different DOM branches.
 */
function findQuestionTextForRadioCheckbox(input) {
  const inputRect = getInputVisibleRect(input);

  // Find all siblings with the same name (the radio/checkbox group)
  const groupSelector = input.name
    ? `input[name="${CSS.escape(input.name)}"]`
    : null;
  const groupInputs = groupSelector
    ? Array.from(document.querySelectorAll(groupSelector))
    : [input];

  // Get the bounding box of the entire group
  let groupTop = Infinity;
  let groupLeft = Infinity;
  let groupRight = -Infinity;
  let groupBottom = -Infinity;

  for (const groupInput of groupInputs) {
    const rect = getInputVisibleRect(groupInput);
    groupTop = Math.min(groupTop, rect.top);
    groupLeft = Math.min(groupLeft, rect.left);
    groupRight = Math.max(groupRight, rect.right);
    groupBottom = Math.max(groupBottom, rect.bottom);
  }

  // Find text elements that are above the group (likely the question)
  const textElements = document.querySelectorAll(
    "span, div, p, label, legend, h1, h2, h3, h4, h5, h6"
  );

  let bestQuestion = null;
  let bestScore = -Infinity;

  for (const el of textElements) {
    // Skip if inside an input or button
    if (el.closest("input, select, textarea, button")) continue;

    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;

    // Get the text content
    const text = el.innerText?.trim() || "";
    if (text.length < 5 || text.length > 200) continue;

    // Skip if it looks like an option label (short text next to an input)
    // Questions are usually longer and contain question marks or specific phrases
    const looksLikeOption = text.length < 30 && !text.includes("?") && !text.includes(":");

    // Score based on position relative to the group
    let score = 0;

    // Must be above or to the left of the group
    if (rect.bottom <= groupTop + 20) {
      // Above the group
      const verticalDistance = groupTop - rect.bottom;
      score = 100 - verticalDistance / 2;

      // Bonus for being horizontally aligned with the group
      const horizontalOverlap =
        Math.min(rect.right, groupRight) - Math.max(rect.left, groupLeft);
      if (horizontalOverlap > 0) {
        score += 20;
      }
    } else if (rect.right <= groupLeft + 20 && rect.top < groupBottom) {
      // To the left of the group, same vertical area
      const horizontalDistance = groupLeft - rect.right;
      score = 80 - horizontalDistance / 2;
    }

    // Bonus for question-like content
    if (text.includes("?")) score += 30;
    if (text.match(/^(are|is|do|does|can|will|have|has|would|could|should)\s/i)) {
      score += 25;
    }
    if (text.includes(":")) score += 10;

    // Penalty for looking like an option
    if (looksLikeOption) score -= 30;

    // Penalty for being an option label (inside a label with a checkbox/radio)
    const parentLabel = el.closest("label");
    if (parentLabel && parentLabel.querySelector("input[type=radio], input[type=checkbox]")) {
      score -= 50;
    }

    if (score > bestScore && score > 0) {
      bestScore = score;
      bestQuestion = text;
    }
  }

  return bestQuestion;
}

// ============================================================================
// Button Group & Combobox Extraction
// ============================================================================

/**
 * Find the nearest label text for a non-input element (button group container,
 * custom combobox, etc.) by walking up the DOM tree.
 *
 * Looks for text elements in ancestor containers that aren't inside the
 * target element itself. Returns the first reasonable label found.
 */
function findNearestLabelText(element) {
  // Try aria-label on the element or its ancestors
  const ariaLabel =
    element.getAttribute("aria-label") ||
    element.closest("[aria-label]")?.getAttribute("aria-label");
  if (ariaLabel && !isButtonLikeText(ariaLabel)) return ariaLabel;

  // Try aria-labelledby
  const labelledBy = element.getAttribute("aria-labelledby");
  if (labelledBy) {
    const labelEl = document.getElementById(labelledBy);
    if (labelEl) {
      const text = labelEl.textContent.trim().replace(/\s+/g, " ");
      if (text && !isButtonLikeText(text)) return text;
    }
  }

  // Walk up to find a wrapper that contains both a label and the element
  let wrapper = element.parentElement;
  for (let i = 0; i < 5 && wrapper && wrapper !== document.body; i++) {
    const textElements = wrapper.querySelectorAll(
      "span, div, p, label, legend, h1, h2, h3, h4, h5, h6"
    );
    for (const el of textElements) {
      // Skip if inside the target element itself
      if (element.contains(el)) continue;
      // Skip if inside a button
      if (el.closest("button")) continue;
      // Skip if not visible
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) continue;

      const text = el.innerText?.trim() || "";
      if (text.length >= 3 && text.length <= 200 && !isButtonLikeText(text)) {
        return text;
      }
    }
    wrapper = wrapper.parentElement;
  }

  return null;
}

/**
 * Extract button toggle groups from a container.
 *
 * Modern ATS forms (Ashby, etc.) use plain <button> elements for Yes/No
 * questions instead of <input type="radio">. These are invisible to standard
 * input queries. We detect groups of 2-5 sibling buttons with short text
 * as toggle groups.
 */
function extractButtonGroups(container) {
  const fields = [];

  // Group all buttons by their parent element
  const parentGroups = new Map();
  const allButtons = container.querySelectorAll("button");

  for (const btn of allButtons) {
    const text = btn.textContent.trim();

    // Skip buttons that don't look like toggle options
    if (!text || text.length > 40) continue;
    if (btn.type === "submit") continue;
    if (isSubmitText(text)) continue;
    if (btn.closest('nav, [role="navigation"], [role="toolbar"], [role="menubar"]')) continue;

    const parent = btn.parentElement;
    if (!parent) continue;

    if (!parentGroups.has(parent)) parentGroups.set(parent, []);
    parentGroups.get(parent).push(btn);
  }

  for (const [parent, buttons] of parentGroups) {
    // Toggle groups have 2-6 options (Yes/No, gender options, etc.)
    if (buttons.length < 2 || buttons.length > 6) continue;

    // All buttons must be visible
    if (!buttons.every((btn) => isVisible(btn))) continue;

    // Find label for this group
    const label = findNearestLabelText(parent);

    // Build options
    const options = buttons.map((btn) => ({
      value: btn.textContent.trim(),
      text: btn.textContent.trim(),
    }));

    // Check for currently selected button
    const selectedBtn = buttons.find(
      (btn) =>
        btn.getAttribute("aria-pressed") === "true" ||
        btn.classList.contains("selected") ||
        btn.classList.contains("active") ||
        btn.getAttribute("data-state") === "on"
    );

    fields.push({
      selector: getSelector(parent),
      type: "button_group",
      id: parent.id || null,
      value: selectedBtn ? selectedBtn.textContent.trim() : null,
      label: label,
      context: null,
      options: options,
    });
  }

  return fields;
}

/**
 * Extract non-input combobox elements from a container.
 *
 * Some ATS forms use <div role="combobox"> instead of <select> for searchable
 * dropdowns. Input elements with role="combobox" are already handled by the
 * main extraction loop (via getFieldType), but non-input comboboxes need
 * separate detection.
 */
function extractNonInputComboboxes(container, labelMatches) {
  const fields = [];
  const comboboxes = container.querySelectorAll('[role="combobox"]');

  for (const cb of comboboxes) {
    // Skip input/select/textarea - already handled by main extraction loop
    if (["INPUT", "SELECT", "TEXTAREA"].includes(cb.tagName)) continue;
    if (!isVisible(cb)) continue;

    const selector = getSelector(cb);

    // Find label: try explicit associations first, then DOM walking
    let label = getExplicitLabel(cb) || findNearestLabelText(cb);

    // Get placeholder text for context
    const placeholder =
      cb.getAttribute("placeholder") || cb.getAttribute("aria-placeholder") || null;

    fields.push({
      selector: selector,
      type: "combobox",
      id: cb.id || null,
      value: null,
      label: label,
      context: placeholder ? `Placeholder: ${placeholder}` : null,
      options: null, // Options load dynamically on input
    });
  }

  return fields;
}

/**
 * Get options for a select element.
 */
function getSelectOptions(select) {
  return Array.from(select.options).map((opt) => ({
    value: opt.value,
    text: opt.textContent.trim(),
    selected: opt.selected,
  }));
}

/**
 * Get options for radio/checkbox groups.
 * Returns array of {value, text} dicts like getSelectOptions().
 */
function getRadioCheckboxOptions(input) {
  const name = input.name;
  if (!name) {
    // Single checkbox without group
    const label = findRadioLabel(input);
    return [{ value: input.value || "on", text: label || input.value || "on" }];
  }

  // Find all inputs with same name
  const siblings = document.querySelectorAll(`input[name="${CSS.escape(name)}"]`);
  return Array.from(siblings).map((sib) => {
    const label = findRadioLabel(sib);
    return { value: sib.value, text: label || sib.value };
  });
}

/**
 * Get the current value of a field.
 */
function getCurrentValue(input) {
  if (input.type === "file") {
    return input.files?.length > 0 ? input.files[0].name : null;
  }
  if (input.type === "checkbox") {
    return input.checked;
  }
  return input.value || null;
}

// ============================================================================
// Submit Button Detection
// ============================================================================

/**
 * Find the submit button for the form.
 */
function findSubmitButton() {
  // 1. Look for explicit submit input
  const submitInput = document.querySelector('input[type="submit"]');
  if (submitInput && isVisible(submitInput)) {
    return {
      id: submitInput.id || null,
      text: submitInput.value || "Submit",
      selector: getSelector(submitInput),
    };
  }

  // 2. Look for button[type="submit"]
  const submitBtn = document.querySelector('button[type="submit"]');
  if (submitBtn && isVisible(submitBtn)) {
    return {
      id: submitBtn.id || null,
      text: submitBtn.textContent.trim() || "Submit",
      selector: getSelector(submitBtn),
    };
  }

  // 3. Look for buttons with submit-like text inside forms
  const forms = document.querySelectorAll("form");
  for (const form of forms) {
    const buttons = form.querySelectorAll('button, input[type="button"]');
    for (const btn of buttons) {
      const text = btn.textContent?.trim() || btn.value || "";
      if (isSubmitText(text) && isVisible(btn)) {
        return {
          id: btn.id || null,
          text: text,
          selector: getSelector(btn),
        };
      }
    }
  }

  // 4. Look for any button with submit-like text on page
  const allButtons = document.querySelectorAll("button, input[type='button'], a.btn, a.button");
  for (const btn of allButtons) {
    const text = btn.textContent?.trim() || btn.value || "";
    if (isSubmitText(text) && isVisible(btn)) {
      return {
        id: btn.id || null,
        text: text,
        selector: getSelector(btn),
      };
    }
  }

  return null;
}

/**
 * Check if text looks like a submit button label.
 */
function isSubmitText(text) {
  const patterns = [
    /^submit$/i,
    /^submit\s+application$/i,
    /^apply$/i,
    /^apply\s+now$/i,
    /^apply\s+for\s+this\s+(job|position|role)$/i,
    /^send$/i,
    /^send\s+application$/i,
    /^complete$/i,
    /^complete\s+application$/i,
    /^finish$/i,
  ];
  return patterns.some((p) => p.test(text.trim()));
}

/**
 * Get a CSS selector for an element.
 * Generates unique selectors even for elements with identical structure.
 */
function getSelector(el) {
  if (el.id) {
    return `#${CSS.escape(el.id)}`;
  }
  if (el.name) {
    return `[name="${CSS.escape(el.name)}"]`;
  }

  // Build a path selector with nth-of-type for uniqueness
  const path = [];
  let current = el;
  while (current && current !== document.body) {
    let selector = current.tagName.toLowerCase();
    if (current.id) {
      selector = `#${CSS.escape(current.id)}`;
      path.unshift(selector);
      break;
    }

    // Add nth-of-type to differentiate siblings with same tag
    const parent = current.parentElement;
    if (parent) {
      const siblings = Array.from(parent.children).filter(
        (child) => child.tagName === current.tagName
      );
      if (siblings.length > 1) {
        const index = siblings.indexOf(current) + 1;
        selector += `:nth-of-type(${index})`;
      }
    }

    if (current.className && typeof current.className === "string") {
      const classes = current.className.trim().split(/\s+/).slice(0, 2);
      if (classes.length > 0) {
        selector += "." + classes.map((c) => CSS.escape(c)).join(".");
      }
    }
    path.unshift(selector);
    current = current.parentElement;
  }

  return path.join(" > ");
}

// ============================================================================
// Apply Button Detection
// ============================================================================

/**
 * Find an Apply button on the page.
 */
/**
 * Detect cross-origin ATS iframes that contain the application form.
 * Returns the iframe src URL if found, or null.
 *
 * Many companies embed ATS forms in iframes on their own domain.
 * Content scripts can't access cross-origin iframes, so we detect them
 * and redirect to the iframe src directly where we CAN extract form fields.
 */
function detectAtsIframe() {
  // ATS domains to look for in iframe src. We parse the iframe src as a URL
  // and check the hostname, to avoid false positives from query params
  // (e.g., a Google API iframe with "greenhouse.io" in its parent= param).
  const atsDomains = [
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "dover.com",
    "ycombinator.com",
    "workatastartup.com",
    "myworkdayjobs.com",
    "workday.com",
    "icims.com",
    "smartrecruiters.com",
    "jobvite.com",
    "bamboohr.com",
    "applytojob.com",
  ];

  // Also check by well-known iframe IDs (more specific, no false positives)
  const grnhse = document.querySelector('iframe#grnhse_iframe');
  if (grnhse && grnhse.src) {
    return grnhse.src;
  }

  // Check all iframes on the page
  const currentHost = window.location.hostname;
  const iframes = document.querySelectorAll('iframe[src]');

  for (const iframe of iframes) {
    try {
      const iframeUrl = new URL(iframe.src);
      const iframeHost = iframeUrl.hostname;

      // Skip if iframe is same-origin (not a cross-origin ATS embed)
      if (iframeHost === currentHost) continue;

      // Skip if we're already on this ATS domain (avoid redirect loops)
      for (const domain of atsDomains) {
        if (currentHost.endsWith(domain)) continue;
        if (iframeHost.endsWith(domain)) {
          return iframe.src;
        }
      }
    } catch (e) {
      // Invalid URL, skip
    }
  }

  return null;
}

function findApplyButton() {
  // Priority 1: Selector-based detection
  const selectors = [
    'a[href*="/apply"]',
    'a[href*="apply"]',
    'button[data-action="apply"]',
    "a.apply-button",
    "button.apply-button",
    '[class*="apply-btn"]',
    '[class*="apply_btn"]',
  ];

  for (const selector of selectors) {
    try {
      const el = document.querySelector(selector);
      if (el && isVisible(el) && isApplyElement(el)) {
        return el;
      }
    } catch (e) {
      // Invalid selector, skip
    }
  }

  // Priority 2: Text-based detection
  const textPatterns = [
    /^apply$/i,
    /^apply\s+now$/i,
    /^apply\s+for\s+this\s+(job|position|role)$/i,
    /^start\s+application$/i,
    /^begin\s+application$/i,
  ];

  const candidates = document.querySelectorAll("a, button");
  for (const el of candidates) {
    const text = el.textContent.trim();
    if (textPatterns.some((p) => p.test(text)) && isVisible(el)) {
      return el;
    }
  }

  return null;
}

/**
 * Verify an element looks like an Apply button.
 */
function isApplyElement(el) {
  const text = el.textContent.trim().toLowerCase();
  return text.includes("apply") || text.includes("start") || el.tagName === "BUTTON";
}

// ============================================================================
// Visibility Helpers
// ============================================================================

/**
 * Check if an element is visible.
 */
function isVisible(el) {
  if (!el) return false;

  // Check if element is in DOM
  if (!el.isConnected) return false;

  // Check computed style
  const style = window.getComputedStyle(el);
  if (style.display === "none") return false;
  if (style.visibility === "hidden") return false;
  if (style.opacity === "0") return false;

  // Check dimensions
  const rect = el.getBoundingClientRect();
  if (rect.width === 0 && rect.height === 0) return false;

  return true;
}

/**
 * Check if a form input is functional (visible or has visible wrapper).
 * Handles cases like hidden inputs inside visible styled wrappers.
 */
function isInputFunctional(input) {
  // If the input itself is visible, it's functional
  if (isVisible(input)) return true;

  // For certain input types, check if parent container is visible
  // Many modern UIs hide the actual input but show a styled wrapper:
  // - Checkboxes/radios: styled toggle buttons
  // - File inputs: styled dropzones or upload buttons
  // - Textareas: sometimes wrapped in custom editors
  const typesWithHiddenInputs = ["checkbox", "radio", "file"];
  const tagName = input.tagName.toLowerCase();

  if (typesWithHiddenInputs.includes(input.type) || tagName === "textarea") {
    // Check up to 5 levels of parent for a visible container
    let parent = input.parentElement;
    for (let i = 0; i < 5 && parent; i++) {
      if (isVisible(parent)) {
        // Parent is visible - this is likely a styled component
        return true;
      }
      parent = parent.parentElement;
    }
  }

  return false;
}

/**
 * Find the visible clickable element for a hidden input.
 * Many modern UIs (Ashby, etc.) hide the actual radio/checkbox input and wrap
 * it in a styled label or div. We need to click the visible wrapper to trigger
 * the framework's event handlers, just like a real user would.
 */
function findVisibleClickTarget(input) {
  if (isVisible(input)) return input;

  let el = input.parentElement;
  for (let i = 0; i < 5 && el; i++) {
    if (isVisible(el)) return el;
    el = el.parentElement;
  }

  return input; // fallback
}

// ============================================================================
// Main Form Discovery
// ============================================================================

/**
 * Find and extract the application form.
 * If form is not directly on page, tries to find and click Apply button.
 */
async function findApplicationForm() {
  const initialUrl = window.location.href;

  // Step 1: Check for cross-origin ATS iframes FIRST
  // Many companies embed Greenhouse/Lever/etc forms in iframes on their own domain.
  // Content scripts can't access cross-origin iframes, so navigate directly to
  // the iframe src where we CAN extract form fields. This must run before any
  // other checks because the iframe IS the application form.
  const atsIframeUrl = detectAtsIframe();
  if (atsIframeUrl) {
    debugLog(`Found ATS iframe, redirecting to: ${atsIframeUrl}`);
    return {
      found: false,
      navigated: false,
      initial_url: initialUrl,
      final_url: initialUrl,
      apply_button_url: atsIframeUrl,
    };
  }

  // Step 2: Check for Apply button that would navigate to another page
  // Many job pages have other forms (newsletter, beta signup) but the real
  // application is behind an Apply button that may link to an external ATS
  const applyButton = findApplyButton();

  if (applyButton) {
    // Check if the Apply button would navigate the page (has an href that
    // changes the URL). If so, return the URL for background.js to handle
    // navigation — never click an <a> that would destroy the content script.
    // Hash-only links (#apply) and javascript: URIs are safe to click.
    const href = applyButton.getAttribute("href");
    if (href) {
      try {
        const targetUrl = new URL(href, window.location.href);
        const wouldNavigate =
          targetUrl.protocol !== "javascript:" &&
          (targetUrl.origin !== window.location.origin ||
            targetUrl.pathname !== window.location.pathname);
        if (wouldNavigate) {
          debugLog(`Found Apply button with navigating URL: ${targetUrl.href}`);
          return {
            found: false,
            navigated: false,
            initial_url: initialUrl,
            final_url: initialUrl,
            apply_button_url: targetUrl.href,
          };
        }
      } catch (e) {
        // Invalid URL, continue with normal flow
      }
    }
  }

  // Step 3: Check if form exists on current page
  let inputs = extractFormFields();
  if (inputs.length > 0) {
    debugLog(`Found form with ${inputs.length} inputs`);
    return {
      found: true,
      navigated: false,
      initial_url: initialUrl,
      final_url: window.location.href,
      inputs: inputs,
      submit_button: findSubmitButton(),
    };
  }

  // Step 4: No form on page - try clicking Apply button if we found one
  if (!applyButton) {
    // Last resort: try /apply URL convention (e.g., Stripe uses /jobs/.../apply
    // with no link to it from the listing page). Only on job-like URLs.
    const currentPath = window.location.pathname.replace(/\/$/, "");
    const jobPathPatterns = ["/jobs/", "/careers/", "/positions/", "/openings/", "/role/", "/job/"];
    const isJobPage = jobPathPatterns.some((p) => currentPath.includes(p));
    if (isJobPage && !currentPath.endsWith("/apply")) {
      const applyUrl = window.location.origin + currentPath + "/apply" + window.location.search;
      debugLog(`No form or Apply button found, trying /apply convention: ${applyUrl}`);
      return {
        found: false,
        navigated: false,
        initial_url: initialUrl,
        final_url: initialUrl,
        apply_button_url: applyUrl,
      };
    }

    debugLog("No form or Apply button found");
    return {
      found: false,
      initial_url: initialUrl,
      final_url: window.location.href,
      error: "No form or Apply button found",
    };
  }

  // Click Apply button (same-origin, might open modal or navigate)
  debugLog("Clicking Apply button:", applyButton.textContent.trim());
  applyButton.click();

  // Step 5: Wait for result (navigation or DOM change)
  await waitForFormOrNavigation();

  // Step 6: Extract form from new state
  inputs = extractFormFields();
  const finalUrl = window.location.href;
  const navigated = finalUrl !== initialUrl;

  if (inputs.length === 0) {
    debugLog("Apply button clicked but no form found");
    return {
      found: false,
      navigated: navigated,
      initial_url: initialUrl,
      final_url: finalUrl,
      error: "Apply button clicked but no form found",
    };
  }

  debugLog(`Found form with ${inputs.length} inputs after clicking Apply`);
  return {
    found: true,
    navigated: navigated,
    initial_url: initialUrl,
    final_url: finalUrl,
    inputs: inputs,
    submit_button: findSubmitButton(),
  };
}

/**
 * Wait for either navigation or form appearing via DOM mutation.
 */
function waitForFormOrNavigation(timeout = 5000) {
  const startUrl = window.location.href;

  return new Promise((resolve) => {
    let resolved = false;

    const cleanup = () => {
      if (!resolved) {
        resolved = true;
        observer.disconnect();
        clearInterval(checkUrl);
        clearTimeout(timeoutId);
      }
    };

    // Watch for URL changes
    const checkUrl = setInterval(() => {
      if (window.location.href !== startUrl) {
        debugLog("URL changed, waiting for page load");
        cleanup();
        // Give the new page time to render
        setTimeout(resolve, 1500);
      }
    }, 100);

    // Watch for DOM changes that might indicate form appeared
    const observer = new MutationObserver(() => {
      const fields = extractFormFields();
      if (fields.length > 0) {
        debugLog("Form appeared in DOM");
        cleanup();
        // Short delay for any remaining rendering
        setTimeout(resolve, 500);
      }
    });

    observer.observe(document.body, {
      childList: true,
      subtree: true,
    });

    // Timeout fallback
    const timeoutId = setTimeout(() => {
      debugLog("Timeout waiting for form/navigation");
      cleanup();
      resolve();
    }, timeout);
  });
}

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
  // Snapshot current fields before filling — used to detect conditional fields
  // that appear after filling (e.g., "Other" text box after selecting "Other")
  const beforeSelectors = new Set(extractFormFields().map((f) => f.selector));

  const results = [];

  for (const field of fields) {
    const result = { selector: field.selector, success: false };

    try {
      const element = document.querySelector(field.selector);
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
        const fillResult = fillButtonGroup(element, field.value);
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
      const fillResult = fillInputByType(element, inputType, field.value);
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
  const afterFields = extractFormFields();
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
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));

    debugLog(`File input filled: ${fileName}`);
    return { success: true };
  } catch (error) {
    console.error("[Melting] File fill error:", error);
    return { success: false, error: error.message };
  }
}

/**
 * Fill an input element based on its type.
 */
function fillInputByType(input, inputType, value) {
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
        return fillRadio(input, value);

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
 * Uses progressive matching like fillSelect():
 * exact value -> case-insensitive value -> exact label -> case-insensitive label -> partial label.
 */
function fillRadio(input, value) {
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

  // Strategy 1: Exact value match
  target = radioLabels.find((r) => r.value === value);

  // Strategy 2: Case-insensitive value match
  if (!target) {
    target = radioLabels.find((r) => r.value.toLowerCase() === valueLower);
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

  // Click the visible wrapper element (for styled toggle buttons / React components).
  // Many modern UIs hide the actual <input type="radio"> and listen for clicks
  // on the parent label/div instead.
  const clickTarget = findVisibleClickTarget(target.radio);
  clickTarget.click();

  // Ensure DOM state is correct (click may or may not have set .checked)
  if (!target.radio.checked) {
    target.radio.checked = true;
    target.radio.dispatchEvent(new Event("change", { bubbles: true }));
    target.radio.dispatchEvent(new Event("input", { bubbles: true }));
  }

  return { success: true };
}

/**
 * Find the label text for a radio button.
 */
function findRadioLabel(radio) {
  // Check for wrapping label
  const parentLabel = radio.closest("label");
  if (parentLabel) {
    const clone = parentLabel.cloneNode(true);
    clone.querySelectorAll("input").forEach((el) => el.remove());
    return clone.textContent.trim();
  }

  // Check for label[for]
  if (radio.id) {
    const label = document.querySelector(`label[for="${CSS.escape(radio.id)}"]`);
    if (label) return label.textContent.trim();
  }

  // Check next sibling text
  const nextSibling = radio.nextSibling;
  if (nextSibling && nextSibling.nodeType === Node.TEXT_NODE) {
    return nextSibling.textContent.trim();
  }

  return null;
}

/**
 * Fill a checkbox.
 * Value can be boolean or string "true"/"false".
 */
function fillCheckbox(input, value) {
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
 * Fill a button toggle group by clicking the matching button.
 * Used for Yes/No questions and similar toggle groups in modern ATS forms.
 *
 * @param {HTMLElement} container - The parent element containing the button group
 * @param {string} value - The button text to select (e.g., "Yes", "No")
 */
function fillButtonGroup(container, value) {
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

  // Verify click had effect via common state indicators
  const pressed =
    target.getAttribute("aria-pressed") === "true" ||
    target.getAttribute("aria-checked") === "true" ||
    target.classList.contains("selected") ||
    target.classList.contains("active") ||
    target.getAttribute("data-state") === "on";
  if (!pressed) {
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

  // Focus the input
  input.focus();
  input.dispatchEvent(new Event("focus", { bubbles: false }));
  input.dispatchEvent(new Event("focusin", { bubbles: true }));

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

  // Wait for dropdown options to appear
  await new Promise((resolve) => setTimeout(resolve, 600));

  // Find dropdown options using ARIA relationships, scoped to this combobox
  const listboxId =
    element.getAttribute("aria-owns") ||
    element.getAttribute("aria-controls") ||
    input.getAttribute("aria-owns") ||
    input.getAttribute("aria-controls");
  const listbox = listboxId
    ? document.getElementById(listboxId)
    : document.querySelector('[role="listbox"]');
  if (listbox) {
    const options = Array.from(listbox.querySelectorAll('[role="option"]'));
    if (options.length > 0) {
      const valueLower = value.toLowerCase().trim();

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
        return { success: true };
      }
    }
  }

  // No listbox found - try clicking away to accept the typed value
  input.dispatchEvent(new Event("blur", { bubbles: false }));
  input.dispatchEvent(new Event("focusout", { bubbles: true }));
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

// ============================================================================
// Message Handling (for background script communication)
// ============================================================================

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  debugLog("Content script received message:", message.type);

  if (message.type === "extract_form") {
    // Run form extraction asynchronously
    findApplicationForm()
      .then((result) => {
        debugLog("Form extraction result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form extraction error:", error);
        sendResponse({
          found: false,
          error: error.message,
        });
      });

    return true; // Keep channel open for async response
  }

  if (message.type === "fill_form") {
    // Fill form fields asynchronously
    fillFormFields(message.fields)
      .then((result) => {
        debugLog("Form fill result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form fill error:", error);
        sendResponse({
          success: false,
          error: error.message,
        });
      });

    return true; // Keep channel open for async response
  }

  if (message.type === "submit_form") {
    // Submit form asynchronously
    submitForm()
      .then((result) => {
        debugLog("Form submit result:", result);
        sendResponse(result);
      })
      .catch((error) => {
        console.error("[Melting] Form submit error:", error);
        sendResponse({
          success: false,
          error: error.message,
        });
      });

    return true; // Keep channel open for async response
  }

  if (message.type === "show_melting_panel") {
    showMeltingPanel(message);
    sendResponse({ ok: true });
    return;
  }

  if (message.type === "ping") {
    // Health check
    sendResponse({ ok: true });
    return;
  }

  return false;
});

// ============================================================================
// Message handling for main world test interface
// ============================================================================

// Listen for messages from the main world (content-main.js)
window.addEventListener("message", async (event) => {
  if (event.source !== window) return;
  if (!event.data?.type?.startsWith("__melting_")) return;

  const { type, id } = event.data;

  if (type === "__melting_extract_fields") {
    const result = extractFormFields();
    window.postMessage({ type: "__melting_extract_fields_result", id, result }, "*");
  } else if (type === "__melting_find_form") {
    const result = await findApplicationForm();
    window.postMessage({ type: "__melting_find_form_result", id, result }, "*");
  } else if (type === "__melting_find_apply_button") {
    const btn = findApplyButton();
    const result = btn ? { found: true, text: btn.textContent.trim() } : { found: false };
    window.postMessage({ type: "__melting_find_apply_button_result", id, result }, "*");
  } else if (type === "__melting_find_submit_button") {
    const result = findSubmitButton();
    window.postMessage({ type: "__melting_find_submit_button_result", id, result }, "*");
  } else if (type === "__melting_fill_fields") {
    const result = await fillFormFields(event.data.fields);
    window.postMessage({ type: "__melting_fill_fields_result", id, result }, "*");
  }
});

// ============================================================================
// Melting In-Page Panel
// ============================================================================

let meltingPanelRoot = null;
let meltingPanelState = null;

function getPanelStyles() {
  return `
    .melting-panel {
      position: fixed;
      bottom: 20px;
      right: 20px;
      width: 280px;
      background: #1a1a2e;
      color: #e0e0e0;
      border-radius: 12px;
      box-shadow: 0 8px 32px rgba(0,0,0,0.35);
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      font-size: 14px;
      z-index: 2147483647;
      overflow: hidden;
      animation: melting-slide-in 0.3s ease-out;
      line-height: 1.4;
    }
    @keyframes melting-slide-in {
      from { transform: translateY(20px); opacity: 0; }
      to { transform: translateY(0); opacity: 1; }
    }
    .melting-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 14px;
      background: rgba(255,255,255,0.05);
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .melting-logo {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 600;
      font-size: 13px;
      color: #e0e0e0;
    }
    .melting-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #4ade80;
    }
    .melting-close {
      background: none;
      border: none;
      color: #666;
      cursor: pointer;
      font-size: 18px;
      padding: 2px 4px;
      line-height: 1;
      border-radius: 4px;
    }
    .melting-close:hover { color: #fff; background: rgba(255,255,255,0.1); }
    .melting-body { padding: 14px; }
    .melting-job {
      font-weight: 500;
      font-size: 13px;
      margin-bottom: 2px;
      color: #f0f0f0;
    }
    .melting-company {
      font-size: 12px;
      color: #888;
      margin-bottom: 10px;
    }
    .melting-status {
      font-size: 12px;
      color: #4ade80;
      margin-bottom: 10px;
    }
    .melting-status.error { color: #f87171; }
    .melting-actions { display: flex; gap: 8px; }
    .melting-btn {
      flex: 1;
      padding: 8px 12px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
      transition: opacity 0.15s;
      font-family: inherit;
    }
    .melting-btn:hover { opacity: 0.85; }
    .melting-btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .melting-btn-primary { background: #6366f1; color: white; }
    .melting-btn-success { background: #4ade80; color: #1a1a2e; }
    .melting-btn-ghost { background: rgba(255,255,255,0.1); color: #e0e0e0; }
    .melting-spinner {
      display: inline-block;
      width: 12px;
      height: 12px;
      border: 2px solid rgba(255,255,255,0.3);
      border-top-color: white;
      border-radius: 50%;
      animation: melting-spin 0.6s linear infinite;
      vertical-align: middle;
      margin-right: 6px;
    }
    @keyframes melting-spin { to { transform: rotate(360deg); } }
  `;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function showMeltingPanel(data) {
  if (!meltingPanelRoot) {
    const host = document.createElement("div");
    host.id = "melting-ext-panel";
    const shadow = host.attachShadow({ mode: "closed" });

    const style = document.createElement("style");
    style.textContent = getPanelStyles();

    const panel = document.createElement("div");
    panel.className = "melting-panel";

    shadow.appendChild(style);
    shadow.appendChild(panel);
    document.body.appendChild(host);

    meltingPanelRoot = { host, shadow, panel };
  }

  meltingPanelState = { ...meltingPanelState, ...data };
  renderMeltingPanel();
}

// SECURITY: All user-supplied strings (job_title, company_name, error messages)
// MUST be passed through escapeHtml() before insertion into innerHTML.
function renderMeltingPanel() {
  if (!meltingPanelRoot || !meltingPanelState) return;

  const { panel } = meltingPanelRoot;
  const state = meltingPanelState;

  let statusHtml = "";
  let actionsHtml = "";

  switch (state.mode) {
    case "draft_found":
      statusHtml = '<div class="melting-status">Draft ready to auto-fill</div>';
      actionsHtml =
        '<button class="melting-btn melting-btn-primary" data-action="auto-fill">Auto-Fill</button>';
      break;

    case "filling":
      statusHtml =
        '<div class="melting-status"><span class="melting-spinner"></span>Filling form...</div>';
      break;

    case "filled":
      statusHtml = '<div class="melting-status">Form filled successfully</div>';
      break;

    case "marking":
      statusHtml = '<div class="melting-status">Form filled successfully</div>';
      actionsHtml =
        '<button class="melting-btn melting-btn-success" disabled>Marking...</button>';
      break;

    case "applied":
      statusHtml = '<div class="melting-status">Marked as applied!</div>';
      break;

    case "error":
      statusHtml =
        '<div class="melting-status error">' +
        escapeHtml(state.error || "Something went wrong") +
        "</div>";
      actionsHtml =
        '<button class="melting-btn melting-btn-ghost" data-action="auto-fill">Retry</button>';
      break;
  }

  // Always show "Mark as Applied" when we have a job_id (unless already marking/applied)
  if (state.job_id && state.mode !== "marking" && state.mode !== "applied") {
    actionsHtml +=
      '<button class="melting-btn melting-btn-success" data-action="mark-applied">Mark as Applied</button>';
  }

  panel.innerHTML =
    '<div class="melting-header">' +
    '<div class="melting-logo"><div class="melting-dot"></div>Melting</div>' +
    '<button class="melting-close" data-action="close">&times;</button>' +
    "</div>" +
    '<div class="melting-body">' +
    (state.job_title
      ? '<div class="melting-job">' + escapeHtml(state.job_title) + "</div>"
      : "") +
    (state.company_name
      ? '<div class="melting-company">' + escapeHtml(state.company_name) + "</div>"
      : "") +
    statusHtml +
    '<div class="melting-actions">' +
    actionsHtml +
    "</div>" +
    "</div>";

  panel.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", handlePanelAction);
  });
}

function handlePanelAction(e) {
  const action = e.target.closest("[data-action]")?.dataset.action;
  if (!action) return;

  switch (action) {
    case "close":
      hideMeltingPanel();
      break;

    case "auto-fill":
      showMeltingPanel({ mode: "filling" });
      chrome.runtime.sendMessage(
        {
          type: "check_and_fill_draft",
          url: window.location.href,
        },
        (result) => {
          if (chrome.runtime.lastError) {
            showMeltingPanel({ mode: "error", error: "Extension disconnected" });
            return;
          }
          if (result?.success) {
            showMeltingPanel({
              mode: "filled",
              job_id: result.job_id,
              job_title: result.job_title || meltingPanelState?.job_title,
              company_name: result.company_name || meltingPanelState?.company_name,
            });
          } else {
            showMeltingPanel({
              mode: "error",
              error: result?.no_draft
                ? "No saved draft found for this page"
                : result?.error || "Failed to fill form",
            });
          }
        }
      );
      break;

    case "mark-applied":
      if (meltingPanelState?.job_id) {
        showMeltingPanel({ mode: "marking" });
        chrome.runtime.sendMessage(
          {
            type: "mark_as_applied",
            job_id: meltingPanelState.job_id,
          },
          (result) => {
            if (chrome.runtime.lastError || !result?.success) {
              showMeltingPanel({ mode: "filled" });
              return;
            }
            showMeltingPanel({ mode: "applied" });
            setTimeout(hideMeltingPanel, 2000);
          }
        );
      }
      break;
  }
}

function hideMeltingPanel() {
  if (meltingPanelRoot) {
    meltingPanelRoot.host.remove();
    meltingPanelRoot = null;
    meltingPanelState = null;
  }
}

// Auto-check for draft on page load (skip Melting pages and non-http)
if (
  window.location.protocol.startsWith("http") &&
  !window.location.hostname.includes("melting")
) {
  chrome.runtime.sendMessage(
    {
      type: "check_draft_for_page",
      url: window.location.href,
    },
    (result) => {
      if (chrome.runtime.lastError) return;
      if (result?.has_draft) {
        showMeltingPanel({
          mode: "draft_found",
          job_id: result.job_id,
          job_title: result.job_title,
          company_name: result.company_name,
        });
      }
    }
  );
}

debugLog("Content script ready (isolated world).");
