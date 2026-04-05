/**
 * Melting Extension Content Script
 *
 * Handles form detection and extraction on job application pages.
 * Runs in the context of web pages matched by manifest.json content_scripts.
 */

// Debug logging - set to true during development
const DEBUG = false;

// Delay (ms) after filling to detect conditional fields that appear via JS event handlers
const CONDITIONAL_FIELD_DETECT_DELAY_MS = 1500;

// Delay (ms) to wait for combobox dropdown to open
const COMBOBOX_OPEN_DELAY_MS = 500;

// Delay (ms) before starting to fill form (let React hydrate/settle)
const FILL_START_DELAY_MS = 400;

function debugLog(...args) {
  if (DEBUG) console.log("[Melting]", ...args);
}

debugLog("Content script loaded on:", window.location.href);

// ============================================================================
// Job Data Extraction (for Save Job capture)
// ============================================================================

function extractJobData() {
  // Tier 1: JSON-LD JobPosting
  const jsonLd = extractJsonLdJobPosting();
  if (jsonLd) return { ...jsonLd, tier: 1 };

  // Tier 2: OG tags + title parsing
  const ogData = extractFromOgTags();
  if (ogData.title || ogData.company) return { ...ogData, tier: 2 };

  // Tier 3: document.title pattern matching only
  const titleData = extractFromTitle();
  return { ...titleData, tier: 3 };
}

function extractJsonLdJobPosting() {
  const scripts = document.querySelectorAll('script[type="application/ld+json"]');

  for (const script of scripts) {
    let parsed;
    try {
      parsed = JSON.parse(script.textContent);
    } catch (e) {
      // Malformed JSON-LD — skip, don't block tier 2/3
      continue;
    }

    // Handle @graph arrays
    const items = Array.isArray(parsed) ? parsed
      : parsed["@graph"] ? parsed["@graph"]
      : [parsed];

    for (const item of items) {
      if (item["@type"] === "JobPosting") {
        const title = item.title || "";
        const company = item.hiringOrganization?.name || "";
        let company_domain = null;

        // Extract domain from hiringOrganization.sameAs
        const sameAs = item.hiringOrganization?.sameAs;
        if (sameAs) {
          try {
            const url = new URL(sameAs);
            company_domain = url.hostname.replace(/^www\./, "");
          } catch (e) {
            // Invalid URL in sameAs — skip domain extraction
          }
        }

        return { title, company, company_domain };
        // Take first JobPosting if multiple
      }
    }
  }

  return null;
}

function extractFromOgTags() {
  const ogTitle = document.querySelector('meta[property="og:title"]')?.content || "";

  // Try document.title first — often more complete (e.g. Greenhouse includes
  // "Job Application for X at Y" while OG title only has "X - Department")
  const titleParsed = parseJobTitle(document.title);
  if (titleParsed.company) {
    return { title: titleParsed.title, company: titleParsed.company, company_domain: null };
  }

  // Fall back to OG title
  if (ogTitle) {
    const ogParsed = parseJobTitle(ogTitle);
    return { title: ogParsed.title, company: ogParsed.company, company_domain: null };
  }

  return { title: titleParsed.title, company: "", company_domain: null };
}

function extractFromTitle() {
  const parsed = parseJobTitle(document.title);
  return { title: parsed.title, company: parsed.company, company_domain: null };
}

function parseJobTitle(rawTitle) {
  const title = rawTitle.trim();
  if (!title) return { title: "", company: "" };

  // Pattern 1: "Job Application for X at Y"
  const appMatch = title.match(/^Job Application for (.+?) at (.+)$/i);
  if (appMatch) return { title: appMatch[1].trim(), company: appMatch[2].trim() };

  // Pattern 2: "X at Y | Z" (e.g., "AI Engineer at Kinro | YC...")
  const atPipeMatch = title.match(/^(.+?) at (.+?)\s*\|/);
  if (atPipeMatch) return { title: atPipeMatch[1].trim(), company: atPipeMatch[2].trim() };

  // Pattern 3: "X | Y | Z" (e.g., "Software Engineer | Opal | LinkedIn")
  const pipeMatch = title.match(/^(.+?)\s*\|\s*(.+?)\s*\|/);
  if (pipeMatch) return { title: pipeMatch[1].trim(), company: pipeMatch[2].trim() };

  // Pattern 4: "X @ Y"
  const atSignMatch = title.match(/^(.+?)\s*@\s*(.+)$/);
  if (atSignMatch) return { title: atSignMatch[1].trim(), company: atSignMatch[2].trim() };

  // Pattern 5: "X - Y" (e.g., "Builder (Staff) - Neon")
  const dashMatch = title.match(/^(.+?)\s*-\s*(.+)$/);
  if (dashMatch) return { title: dashMatch[1].trim(), company: dashMatch[2].trim() };

  // Fallback: entire title as job title, empty company
  return { title, company: "" };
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

  if (message.type === "extract_job_data") {
    try {
      const result = extractJobData();
      debugLog("Job data extraction result:", result);
      sendResponse(result);
    } catch (error) {
      console.error("[Melting] Job data extraction error:", error);
      sendResponse({ title: "", company: "", company_domain: null, tier: 3 });
    }
    return; // Synchronous — no need for return true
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
    const result = await extractFormFields();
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
  } else if (type === "__melting_extract_job_data") {
    const result = extractJobData();
    window.postMessage({ type: "__melting_extract_job_data_result", id, result }, "*");
  }
});

// ============================================================================
// Melting In-Page Panel
// ============================================================================

let meltingPanelRoot = null;
let meltingPanelState = null;
let meltingMiniBtnRoot = null;
let panelPosition = null; // {x, y} for dragged position

// Inline SVG for the M icon (no background, for panel header)
const MELTING_ICON_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 10 44 50" width="20" height="24">
  <defs>
    <linearGradient id="iceGradPanel" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:#a8e6ff"/>
      <stop offset="50%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2"/>
    </linearGradient>
    <linearGradient id="dripGradPanel" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2;stop-opacity:0.8"/>
    </linearGradient>
  </defs>
  <path d="M12 12 L12 42 L20 42 L20 24 L20 12 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M20 12 L32 28 L44 12 L44 20 L32 36 L20 20 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M44 12 L52 12 L52 42 L44 42 L44 24 Z" fill="url(#iceGradPanel)" stroke="#7dd3f0" stroke-width="0.5"/>
  <ellipse cx="14" cy="44" rx="2" ry="3" fill="url(#dripGradPanel)"/>
  <path d="M14 47 Q14 54 14 52" stroke="url(#dripGradPanel)" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="32" cy="44" rx="2.5" ry="3" fill="url(#dripGradPanel)"/>
  <path d="M32 47 Q32 56 32 54" stroke="url(#dripGradPanel)" stroke-width="3.5" stroke-linecap="round"/>
  <ellipse cx="50" cy="44" rx="2" ry="2.5" fill="url(#dripGradPanel)"/>
</svg>`;

// Full logo SVG for mini button (with background)
const MELTING_LOGO_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="44" height="44">
  <defs>
    <linearGradient id="iceGradMini" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:#a8e6ff"/>
      <stop offset="50%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2"/>
    </linearGradient>
    <linearGradient id="highlightMini" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#ffffff;stop-opacity:0.6"/>
      <stop offset="100%" style="stop-color:#ffffff;stop-opacity:0"/>
    </linearGradient>
    <linearGradient id="dripGradMini" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" style="stop-color:#5bc0eb"/>
      <stop offset="100%" style="stop-color:#3a9fc2;stop-opacity:0.8"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="12" fill="#1a1a2e"/>
  <path d="M12 12 L12 42 L20 42 L20 24 L20 12 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M12 12 L16 14 L16 18 L12 16 Z" fill="url(#highlightMini)"/>
  <path d="M20 12 L32 28 L44 12 L44 20 L32 36 L20 20 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M26 16 L32 24 L32 28 L26 20 Z" fill="url(#highlightMini)"/>
  <path d="M44 12 L52 12 L52 42 L44 42 L44 24 Z" fill="url(#iceGradMini)" stroke="#7dd3f0" stroke-width="0.5"/>
  <path d="M44 12 L48 14 L48 18 L44 16 Z" fill="url(#highlightMini)"/>
  <line x1="14" y1="20" x2="18" y2="24" stroke="#ffffff" stroke-width="0.5" opacity="0.4"/>
  <line x1="46" y1="20" x2="50" y2="24" stroke="#ffffff" stroke-width="0.5" opacity="0.4"/>
  <ellipse cx="14" cy="44" rx="2" ry="3" fill="url(#dripGradMini)"/>
  <path d="M14 47 Q14 54 14 52" stroke="url(#dripGradMini)" stroke-width="3" stroke-linecap="round"/>
  <ellipse cx="14" cy="54" rx="2" ry="2.5" fill="url(#dripGradMini)"/>
  <ellipse cx="32" cy="44" rx="2.5" ry="3" fill="url(#dripGradMini)"/>
  <path d="M32 47 Q32 56 32 58" stroke="url(#dripGradMini)" stroke-width="3.5" stroke-linecap="round"/>
  <ellipse cx="50" cy="44" rx="2" ry="2.5" fill="url(#dripGradMini)"/>
  <path d="M50 46 Q50 50 50 48" stroke="url(#dripGradMini)" stroke-width="2.5" stroke-linecap="round"/>
</svg>`;

function getPanelStyles() {
  return `
    .melting-panel {
      position: relative;
      width: 100%;
      background: linear-gradient(145deg, #1e1e32 0%, #1a1a2e 100%);
      color: #e0e0e0;
      border-radius: 12px;
      box-shadow: 0 8px 32px rgba(0,0,0,0.4), 0 0 0 1px rgba(255,255,255,0.05);
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      font-size: 14px;
      overflow: hidden;
      animation: melting-slide-in 0.25s ease-out;
      line-height: 1.4;
    }
    @keyframes melting-slide-in {
      from { transform: translateY(16px); opacity: 0; }
      to { transform: translateY(0); opacity: 1; }
    }
    .melting-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      background: linear-gradient(90deg, rgba(91,192,235,0.1) 0%, rgba(58,159,194,0.05) 100%);
      border-bottom: 1px solid rgba(255,255,255,0.06);
      cursor: grab;
      user-select: none;
    }
    .melting-header:active { cursor: grabbing; }
    .melting-header.dragging { cursor: grabbing; }
    .melting-logo {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 600;
      font-size: 13px;
      color: #e0e0e0;
    }
    .melting-logo svg { flex-shrink: 0; }
    .melting-close {
      background: none;
      border: none;
      color: #666;
      cursor: pointer;
      font-size: 18px;
      padding: 4px 6px;
      line-height: 1;
      border-radius: 6px;
      transition: all 0.15s;
    }
    .melting-close:hover { color: #fff; background: rgba(255,255,255,0.1); }
    .melting-body { padding: 14px; }
    .melting-job {
      font-weight: 600;
      font-size: 14px;
      margin-bottom: 4px;
      color: #f0f0f0;
    }
    .melting-company {
      font-size: 12px;
      color: #888;
      margin-bottom: 12px;
    }
    .melting-status {
      font-size: 12px;
      color: #5bc0eb;
      margin-bottom: 12px;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .melting-status.success { color: #4ade80; }
    .melting-status.error { color: #f87171; }
    .melting-actions { display: flex; gap: 8px; }
    .melting-btn {
      flex: 1;
      padding: 10px 14px;
      border: none;
      border-radius: 8px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
      transition: all 0.15s;
      font-family: inherit;
    }
    .melting-btn:hover:not(:disabled) { transform: translateY(-1px); }
    .melting-btn:active:not(:disabled) { transform: translateY(0); }
    .melting-btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .melting-btn-primary {
      background: linear-gradient(135deg, #5bc0eb 0%, #3a9fc2 100%);
      color: #0f1419;
      box-shadow: 0 2px 8px rgba(91,192,235,0.3);
    }
    .melting-btn-primary:hover:not(:disabled) { box-shadow: 0 4px 12px rgba(91,192,235,0.4); }
    .melting-btn-success {
      background: linear-gradient(135deg, #4ade80 0%, #22c55e 100%);
      color: #0f1419;
      box-shadow: 0 2px 8px rgba(74,222,128,0.3);
    }
    .melting-btn-success:hover:not(:disabled) { box-shadow: 0 4px 12px rgba(74,222,128,0.4); }
    .melting-btn-ghost { background: rgba(255,255,255,0.08); color: #e0e0e0; }
    .melting-btn-ghost:hover:not(:disabled) { background: rgba(255,255,255,0.12); }
    .melting-spinner {
      display: inline-block;
      width: 12px;
      height: 12px;
      border: 2px solid rgba(91,192,235,0.2);
      border-top-color: #5bc0eb;
      border-radius: 50%;
      animation: melting-spin 0.7s linear infinite;
    }
    @keyframes melting-spin { to { transform: rotate(360deg); } }
  `;
}

function getMiniBtnStyles() {
  return `
    .melting-mini-btn {
      cursor: pointer;
      border: none;
      background: none;
      padding: 0;
      display: block;
      border-radius: 12px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.4), 0 0 0 1px rgba(255,255,255,0.05);
      transition: all 0.2s ease;
      animation: melting-pop-in 0.2s ease-out;
    }
    .melting-mini-btn:hover {
      transform: scale(1.08);
      box-shadow: 0 6px 24px rgba(0,0,0,0.5), 0 0 0 1px rgba(91,192,235,0.2);
    }
    .melting-mini-btn:active { transform: scale(0.95); }
    @keyframes melting-pop-in {
      from { transform: scale(0.5); opacity: 0; }
      to { transform: scale(1); opacity: 1; }
    }
  `;
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function showMeltingPanel(data) {
  // Only show panel in the top frame, not iframes
  if (window !== window.top) return;

  // Hide mini button if visible
  hideMiniButton();

  if (!meltingPanelRoot) {
    const host = document.createElement("div");
    host.id = "melting-ext-panel";

    // Load saved position or use default (bottom-right)
    chrome.storage.local.get(["meltingPanelPosition"], (result) => {
      if (result.meltingPanelPosition) {
        panelPosition = result.meltingPanelPosition;
        applyPanelPosition(host);
      }
    });

    // Default position (bottom-right) - will be overwritten if saved position exists
    host.style.cssText = `
      position: fixed !important;
      bottom: 20px !important;
      right: 20px !important;
      z-index: 2147483647 !important;
      width: 280px !important;
      height: auto !important;
      display: block !important;
      visibility: visible !important;
      opacity: 1 !important;
      pointer-events: auto !important;
      transform: none !important;
      clip: auto !important;
      overflow: visible !important;
    `;

    const shadow = host.attachShadow({ mode: "closed" });

    const style = document.createElement("style");
    style.textContent = getPanelStyles();

    const panel = document.createElement("div");
    panel.className = "melting-panel";

    shadow.appendChild(style);
    shadow.appendChild(panel);
    document.body.appendChild(host);

    meltingPanelRoot = { host, shadow, panel };

    // Set up dragging
    setupPanelDrag(shadow, host);
  }

  meltingPanelState = { ...meltingPanelState, ...data };
  renderMeltingPanel();
}

function applyPanelPosition(host) {
  if (panelPosition) {
    host.style.bottom = "auto";
    host.style.right = "auto";
    host.style.left = `${panelPosition.x}px`;
    host.style.top = `${panelPosition.y}px`;
  }
}

function setupPanelDrag(shadow, host) {
  let isDragging = false;
  let startX, startY, startLeft, startTop;

  shadow.addEventListener("mousedown", (e) => {
    const header = e.target.closest(".melting-header");
    if (!header || e.target.closest(".melting-close")) return;

    isDragging = true;
    header.classList.add("dragging");

    const rect = host.getBoundingClientRect();
    startX = e.clientX;
    startY = e.clientY;
    startLeft = rect.left;
    startTop = rect.top;

    e.preventDefault();
  });

  document.addEventListener("mousemove", (e) => {
    if (!isDragging) return;

    const dx = e.clientX - startX;
    const dy = e.clientY - startY;

    let newX = startLeft + dx;
    let newY = startTop + dy;

    // Keep panel within viewport
    const panelWidth = 280;
    const panelHeight = host.offsetHeight || 150;
    newX = Math.max(0, Math.min(newX, window.innerWidth - panelWidth));
    newY = Math.max(0, Math.min(newY, window.innerHeight - panelHeight));

    host.style.bottom = "auto";
    host.style.right = "auto";
    host.style.left = `${newX}px`;
    host.style.top = `${newY}px`;

    panelPosition = { x: newX, y: newY };
  });

  document.addEventListener("mouseup", () => {
    if (!isDragging) return;
    isDragging = false;

    const header = shadow.querySelector(".melting-header");
    if (header) header.classList.remove("dragging");

    // Save position
    if (panelPosition) {
      chrome.storage.local.set({ meltingPanelPosition: panelPosition });
    }
  });
}

function showMiniButton() {
  if (window !== window.top) return;
  if (meltingMiniBtnRoot) return;

  const host = document.createElement("div");
  host.id = "melting-ext-mini";

  host.style.cssText = `
    position: fixed !important;
    bottom: 20px !important;
    right: 20px !important;
    z-index: 2147483647 !important;
    display: block !important;
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
  `;

  const shadow = host.attachShadow({ mode: "closed" });

  const style = document.createElement("style");
  style.textContent = getMiniBtnStyles();

  const btn = document.createElement("button");
  btn.className = "melting-mini-btn";
  btn.innerHTML = MELTING_LOGO_SVG;
  btn.title = "Open Melting panel";

  btn.addEventListener("click", () => {
    hideMiniButton();
    // Re-show panel with last known state
    if (meltingPanelState) {
      showMeltingPanel(meltingPanelState);
    } else {
      // Check for draft again
      chrome.runtime.sendMessage(
        { type: "check_draft_for_page", url: window.location.href },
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
  });

  shadow.appendChild(style);
  shadow.appendChild(btn);
  document.body.appendChild(host);

  meltingMiniBtnRoot = { host, shadow, btn };
}

function hideMiniButton() {
  if (meltingMiniBtnRoot) {
    meltingMiniBtnRoot.host.remove();
    meltingMiniBtnRoot = null;
  }
}

// SECURITY: All user-supplied strings (job_title, company_name, error messages)
// MUST be passed through escapeHtml() before insertion into innerHTML.
function renderMeltingPanel() {
  if (!meltingPanelRoot || !meltingPanelState) return;

  const { panel } = meltingPanelRoot;
  const state = meltingPanelState;

  let statusHtml = "";
  let actionsHtml = "";
  let statusClass = "";

  switch (state.mode) {
    case "draft_found":
      statusHtml = "Draft ready to auto-fill";
      actionsHtml =
        '<button class="melting-btn melting-btn-primary" data-action="auto-fill">Auto-Fill</button>';
      break;

    case "filling":
      statusHtml = '<span class="melting-spinner"></span>Filling form...';
      break;

    case "filled":
      statusHtml = "Form filled successfully";
      statusClass = "success";
      break;

    case "marking":
      statusHtml = "Form filled successfully";
      statusClass = "success";
      actionsHtml =
        '<button class="melting-btn melting-btn-success" disabled>Marking...</button>';
      break;

    case "applied":
      statusHtml = "Marked as applied!";
      statusClass = "success";
      break;

    case "error":
      statusHtml = escapeHtml(state.error || "Something went wrong");
      statusClass = "error";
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
    '<div class="melting-logo">' + MELTING_ICON_SVG + '<span>Melting</span></div>' +
    '<button class="melting-close" data-action="close">&times;</button>' +
    "</div>" +
    '<div class="melting-body">' +
    (state.job_title
      ? '<div class="melting-job">' + escapeHtml(state.job_title) + "</div>"
      : "") +
    (state.company_name
      ? '<div class="melting-company">' + escapeHtml(state.company_name) + "</div>"
      : "") +
    '<div class="melting-status' + (statusClass ? " " + statusClass : "") + '">' +
    statusHtml +
    "</div>" +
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
            // Clear state and hide without mini button - task is complete
            setTimeout(() => {
              meltingPanelState = null;
              hideMeltingPanel(false);
            }, 2000);
          }
        );
      }
      break;
  }
}

function hideMeltingPanel(showMini = true) {
  if (meltingPanelRoot) {
    meltingPanelRoot.host.remove();
    meltingPanelRoot = null;
    // Keep meltingPanelState so we can restore it when mini button is clicked
  }
  if (showMini) {
    showMiniButton();
  }
}

// Auto-check for draft on page load (skip Melting pages, non-http, and iframes)
if (
  window === window.top &&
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
