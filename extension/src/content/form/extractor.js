/**
 * Form structure analysis and field detection.
 *
 * Extracts form fields, detects labels, finds apply/submit buttons,
 * and discovers application forms on job pages.
 *
 * Uses top-down semantic label matching to handle modern ATS forms where:
 * - File inputs are hidden inside styled dropzones
 * - Radio button questions are far from the actual inputs
 * - Multiple identical inputs are only distinguishable by visual proximity to labels
 */

// Debug logging - set to true during development
const DEBUG = false;

// Delay (ms) to wait for combobox dropdown to open
const COMBOBOX_OPEN_DELAY_MS = 500;

function debugLog(...args) {
  if (DEBUG) console.log("[Melting]", ...args);
}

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
async function extractFormFields(skipComboboxOptions = false) {
  // Extract all fields from document.body - this includes fields inside forms
  // and any inputs outside forms (common in modern SPAs like Ashby, Greenhouse)
  return await extractFieldsFromContainer(document.body, skipComboboxOptions);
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
async function extractFieldsFromContainer(container, skipComboboxOptions = false) {
  const fields = [];
  const inputs = container.querySelectorAll("input, select, textarea");
  const processedGroups = new Set(); // Track radio/checkbox groups we've already processed
  const comboboxInputs = []; // Track comboboxes for option extraction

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
    } else if (fieldType === "combobox") {
      // Track for async option extraction below
      comboboxInputs.push({ input, field });
    }

    fields.push(field);
  }

  // Extract options from comboboxes by opening their dropdowns
  // Do this sequentially to avoid multiple dropdowns open at once
  // Skip during fill snapshots (skipComboboxOptions=true) to avoid redundant dropdown opens
  if (!skipComboboxOptions) {
    for (const { input, field } of comboboxInputs) {
      const options = await extractComboboxOptions(input);
      if (options && options.length > 0) {
        field.options = options;
      }
    }
  }

  // Extract button toggle groups (Yes/No questions using plain <button> elements)
  const buttonGroups = extractButtonGroups(container);
  fields.push(...buttonGroups);

  // Extract non-input comboboxes (<div role="combobox"> searchable dropdowns)
  const comboboxFields = await extractNonInputComboboxes(container, skipComboboxOptions);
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

  // Check for button group container (div/span with 2+ button children)
  // This handles cases where type wasn't propagated from extraction/matching
  if (input.tagName === "DIV" || input.tagName === "SPAN") {
    const buttons = input.querySelectorAll("button");
    if (buttons.length >= 2 && buttons.length <= 6) {
      // Check if buttons look like toggle options (short text, not submit-like)
      const validButtons = Array.from(buttons).filter((btn) => {
        const text = btn.textContent.trim();
        return text && text.length <= 40 && !isSubmitText(text);
      });
      if (validButtons.length >= 2) {
        return "button_group";
      }
    }
  }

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
 * Check if an element has an "active" or "selected" state via CSS classes.
 * Handles CSS module classes like "_active_y2cw4_58" by checking if any class
 * name contains the keyword as a substring.
 */
function hasActiveClass(element) {
  const classList = element.classList;
  for (const className of classList) {
    const lower = className.toLowerCase();
    if (lower.includes("active") || lower.includes("selected")) {
      return true;
    }
  }
  return false;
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
  // For text/textarea, include placeholder as context (describes field purpose)
  // This helps with YC "Reach out" modals where label matching picks up wrong text
  if (input.tagName === "TEXTAREA" || input.tagName === "INPUT") {
    const placeholder = input.getAttribute("placeholder");
    if (placeholder && placeholder.length > 10) {
      return `Message field: ${placeholder.slice(0, 100)}`;
    }
  }

  // Capture context for radio/checkbox (question) and file inputs (section heading)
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
    if (isSubmitText(text)) continue;
    if (btn.closest('nav, [role="navigation"], [role="toolbar"], [role="menubar"]')) continue;

    // Skip isolated submit buttons, but allow submit buttons that are part of toggle groups
    // (e.g., Ashby Yes/No buttons use type="submit" but have 2+ sibling buttons)
    if (btn.type === "submit") {
      const siblingButtons = btn.parentElement?.querySelectorAll("button");
      if (!siblingButtons || siblingButtons.length < 2) continue;
      // Has sibling buttons - allow it as part of a toggle group
    }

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

    // Check for currently selected button (handles CSS module classes like _active_y2cw4_58)
    const selectedBtn = buttons.find(
      (btn) =>
        btn.getAttribute("aria-pressed") === "true" ||
        btn.getAttribute("data-state") === "on" ||
        hasActiveClass(btn)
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
async function extractNonInputComboboxes(container, skipComboboxOptions = false) {
  const fields = [];
  const comboboxesToExtract = [];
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

    const field = {
      selector: selector,
      type: "combobox",
      id: cb.id || null,
      value: null,
      label: label,
      context: placeholder ? `Placeholder: ${placeholder}` : null,
      options: null,
    };

    fields.push(field);
    comboboxesToExtract.push({ element: cb, field });
  }

  // Extract options from each div-based combobox
  // Skip during fill snapshots (skipComboboxOptions=true) to avoid redundant dropdown opens
  if (!skipComboboxOptions) {
    for (const { element, field } of comboboxesToExtract) {
      // Find the input inside the div combobox (if any)
      const input = element.querySelector("input") || element;
      const options = await extractComboboxOptions(input);
      if (options && options.length > 0) {
        field.options = options;
      }
    }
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
 * Dispatch mouse events with coordinates to trigger React components.
 * React Select and similar libraries require proper mouse events with
 * clientX/clientY to open their dropdowns.
 */
function dispatchMouseEvents(element) {
  const rect = element.getBoundingClientRect();
  const mouseEventInit = {
    bubbles: true,
    cancelable: true,
    view: window,
    clientX: rect.left + rect.width / 2,
    clientY: rect.top + rect.height / 2,
    button: 0,
  };
  element.dispatchEvent(new MouseEvent("mousedown", mouseEventInit));
  element.dispatchEvent(new MouseEvent("mouseup", mouseEventInit));
  element.dispatchEvent(new MouseEvent("click", mouseEventInit));
}

/**
 * Extract options from a combobox by opening its dropdown.
 * React Select and similar components only render options when opened.
 *
 * @param {HTMLElement} input - The combobox input element
 * @returns {Promise<Array|null>} - Array of {value, text} or null if extraction failed
 */
async function extractComboboxOptions(input) {
  try {
    // Dispatch mouse events to open the dropdown
    dispatchMouseEvents(input);

    // Wait for dropdown to render
    await new Promise((resolve) => setTimeout(resolve, COMBOBOX_OPEN_DELAY_MS));

    // Find the listbox - try aria-controls first, then fall back to nearest listbox
    const listboxId = input.getAttribute("aria-controls");
    let listbox = listboxId ? document.getElementById(listboxId) : null;

    // Fallback: find listbox that appeared near this input
    if (!listbox) {
      // Look for a visible listbox in the document
      const listboxes = document.querySelectorAll('[role="listbox"]');
      for (const lb of listboxes) {
        if (lb.offsetParent !== null) {
          // visible
          listbox = lb;
          break;
        }
      }
    }

    let options = null;
    if (listbox) {
      const optionElements = listbox.querySelectorAll('[role="option"]');
      if (optionElements.length > 0) {
        options = Array.from(optionElements).map((opt) => ({
          value: opt.getAttribute("data-value") || opt.textContent.trim(),
          text: opt.textContent.trim(),
        }));
      }
    }

    // Close the dropdown - press Escape
    input.dispatchEvent(
      new KeyboardEvent("keydown", {
        key: "Escape",
        code: "Escape",
        bubbles: true,
      })
    );

    // Also blur to ensure it closes
    input.blur();

    // Delay to let dropdown fully close before next extraction
    await new Promise((resolve) => setTimeout(resolve, 300));

    return options;
  } catch (error) {
    debugLog("Error extracting combobox options:", error);
    return null;
  }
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

/**
 * Find an Apply button on the page.
 */
function findApplyButton() {
  // YC pages have multiple "/apply" links (dropdown menu, footer) that incorrectly
  // match href-based selectors. Skip Priority 1 entirely and use text-based detection.
  const isYcPage =
    window.location.hostname.includes("workatastartup.com") ||
    window.location.hostname.includes("ycombinator.com");

  // Priority 1: Selector-based detection (skip on YC pages)
  if (!isYcPage) {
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
  }

  // Priority 2: Text-based detection
  const textPatterns = [
    /^apply$/i,
    /^apply\s+now$/i,
    /^apply\s+to\s+role/i, // YC uses "Apply to role ›"
    /^apply\s+for\s+this\s+(job|position|role)$/i,
    /^start\s+application$/i,
    /^begin\s+application$/i,
  ];

  const candidates = document.querySelectorAll("a, button");
  for (const el of candidates) {
    const text = el.textContent.trim();
    if (textPatterns.some((p) => p.test(text)) && isVisible(el)) {
      // On YC pages, skip links in nav/footer/dropdown (they link to /apply for YC startup applications)
      if (isYcPage && el.tagName === "A") {
        const inNavOrFooter = el.closest(
          'footer, [role="contentinfo"], nav, [role="navigation"], ' +
            '[class*="dropdown"], [class*="menu"], header, [role="banner"]'
        );
        if (inNavOrFooter) {
          continue;
        }
        // Also skip if href is just "/apply" (YC startup application, not job application)
        const href = el.getAttribute("href");
        if (href === "/apply") {
          continue;
        }
      }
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
  let inputs = await extractFormFields();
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
    // Skip on YC pages - /apply redirects to YC startup application, not job application.
    const isYcPage =
      window.location.hostname.includes("workatastartup.com") ||
      window.location.hostname.includes("ycombinator.com");
    const currentPath = window.location.pathname.replace(/\/$/, "");
    const jobPathPatterns = ["/jobs/", "/careers/", "/positions/", "/openings/", "/role/", "/job/"];
    const isJobPage = jobPathPatterns.some((p) => currentPath.includes(p));
    if (!isYcPage && isJobPage && !currentPath.endsWith("/apply")) {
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
  inputs = await extractFormFields();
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
    let extracting = false;
    const observer = new MutationObserver(() => {
      // Prevent concurrent extractions
      if (extracting) return;
      extracting = true;
      extractFormFields().then((fields) => {
        extracting = false;
        if (fields.length > 0) {
          debugLog("Form appeared in DOM");
          cleanup();
          // Short delay for any remaining rendering
          setTimeout(resolve, 500);
        }
      });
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

export {
  extractFormFields,
  findApplicationForm,
  findSubmitButton,
  findApplyButton,
  isVisible,
  isInputFunctional,
  getFieldType,
  getSelector,
  hasActiveClass,
  findVisibleClickTarget,
  dispatchMouseEvents,
  debugLog,
  isSubmitText,
  isButtonLikeText,
  findRadioLabel,
  COMBOBOX_OPEN_DELAY_MS,
};
