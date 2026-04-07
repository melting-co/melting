/**
 * LinkedIn Connect DOM automation.
 *
 * Flow (each step produces a new DOM state):
 * 1. Find Connect — visible link (2nd-degree) or inside "More" dropdown (3rd+)
 *    1st-degree connections have no Connect option (already connected).
 * 2. Click Connect → dialog "Add a note to your invitation?" appears
 * 3. Click "Add a note" → dialog replaced with textarea + "Send invitation"
 * 4. Fill textarea with connect note
 * 5. Click "Send invitation" (enabled only after text is entered)
 *
 * Verified selectors (Playwright DOM inspection 2026-04-07):
 *   Connect (2nd):     a[aria-label="Invite {name} to connect"] — direct link in main
 *   Connect (3rd+):    a[role="menuitem"] text="Connect" — inside More dropdown
 *   Dialog:            dialog element (sibling of main, not inside it)
 *   Add a note:        button text="Add a note" inside dialog
 *   Textbox:           textarea or [role="textbox"] inside dialog
 *   Send invitation:   button text="Send" inside dialog (disabled until text)
 */

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

/**
 * Poll until fn() returns a truthy value. Returns null on timeout.
 */
async function waitFor(fn, timeoutMs = 5000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const result = fn();
    if (result) return result;
    await delay(300);
  }
  return null;
}

/**
 * Get the shadow root that LinkedIn renders dialogs into.
 * LinkedIn's "interop-outlet" div hosts a shadow DOM for modals.
 */
function getInteropShadowRoot() {
  const host = document.getElementById('interop-outlet');
  return host?.shadowRoot || null;
}

/**
 * Find the Connect element — visible on page or inside "More" dropdown.
 * Does NOT click it — caller handles that.
 * Returns { element, status } where status is 'found', 'already_pending', or 'not_found'.
 */
async function findConnectElement() {
  const mainSection = document.querySelector('main');
  if (!mainSection) return { element: null, status: 'not_found' };

  // Check for "Pending" button (invitation already sent, 2nd-degree)
  for (const btn of mainSection.querySelectorAll('button')) {
    if (btn.textContent.trim() === 'Pending' && btn.offsetParent !== null) {
      return { element: null, status: 'already_pending' };
    }
  }

  // 2nd-degree: Connect link directly visible with aria-label "Invite {name} to connect"
  for (const el of mainSection.querySelectorAll('a')) {
    const label = el.getAttribute('aria-label') || '';
    if (label.includes('to connect') && label.startsWith('Invite') && el.offsetParent !== null) {
      return { element: el, status: 'found' };
    }
  }

  // Also check for a visible Connect button
  for (const btn of mainSection.querySelectorAll('button')) {
    if (btn.textContent.trim() === 'Connect' && btn.offsetParent !== null) {
      return { element: btn, status: 'found' };
    }
  }

  // 3rd+ degree: Connect is inside the "More" dropdown
  let moreBtn = null;
  for (const btn of mainSection.querySelectorAll('button')) {
    if (btn.textContent.trim() === 'More' && btn.offsetParent !== null) {
      moreBtn = btn;
      break;
    }
  }
  if (!moreBtn) return { element: null, status: 'not_found' };

  moreBtn.click();
  await delay(500);

  // Check for "Pending" in dropdown (invitation already sent, 3rd+ degree)
  for (const item of document.querySelectorAll('[role="menuitem"]')) {
    if (item.textContent.trim() === 'Pending') {
      moreBtn.click();
      return { element: null, status: 'already_pending' };
    }
  }

  for (const item of document.querySelectorAll('[role="menuitem"]')) {
    if (item.textContent.trim() === 'Connect') {
      return { element: item, status: 'found' };
    }
  }

  // Not found (1st-degree has no Connect) — close dropdown
  moreBtn.click();
  return { element: null, status: 'not_found' };
}

/**
 * Find a dialog whose heading contains the given text.
 * LinkedIn renders dialogs inside a shadow DOM (div#interop-outlet).
 * Falls back to searching the main document.
 */
function findDialogByHeading(text) {
  const roots = [getInteropShadowRoot(), document].filter(Boolean);
  for (const root of roots) {
    for (const d of root.querySelectorAll('dialog, [role="dialog"]')) {
      const heading = d.querySelector('h1, h2, h3');
      if (heading && heading.textContent.toLowerCase().includes(text.toLowerCase())) {
        return d;
      }
    }
  }
  return null;
}

export async function handleLinkedInConnect(connectNote) {
  // Step 1: Find Connect element
  const { element: connectEl, status } = await findConnectElement();

  if (status === 'already_pending') {
    return { success: false, error: "Invitation already pending — a connect request was already sent to this person" };
  }
  if (!connectEl) {
    return { success: false, error: "No Connect button found — profile may be a 1st-degree connection or not a valid profile page" };
  }

  // Step 2: Click Connect → wait for invitation dialog
  connectEl.click();

  const dialog = await waitFor(
    () => findDialogByHeading('invitation'),
    5000
  );
  if (!dialog) {
    return { success: false, error: "Connect dialog did not appear after clicking Connect" };
  }

  // Step 3: Find "Add a note" button inside the dialog and click it
  const addNoteBtn = await waitFor(() => {
    for (const btn of dialog.querySelectorAll('button')) {
      if (btn.textContent.trim().toLowerCase() === 'add a note') return btn;
    }
    return null;
  }, 3000);

  if (!addNoteBtn) {
    return { success: false, error: "'Add a note' button not found in connect dialog" };
  }

  addNoteBtn.click();

  // Step 4: Wait for the note dialog with textarea
  // After clicking "Add a note", the dialog content is replaced in-place
  // (same dialog element, new content with textbox)
  const textbox = await waitFor(() => {
    // Re-query the dialog since it may have been replaced
    const d = findDialogByHeading('invitation') || dialog;
    return d.querySelector('textarea, [role="textbox"]');
  }, 5000);

  if (!textbox) {
    return { success: false, error: "Note textarea did not appear after clicking 'Add a note'" };
  }

  // Use native setter to trigger framework change detection
  const nativeSetter = Object.getOwnPropertyDescriptor(
    window.HTMLTextAreaElement.prototype, 'value'
  )?.set || Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype, 'value'
  )?.set;

  if (nativeSetter) {
    nativeSetter.call(textbox, connectNote);
  } else {
    textbox.value = connectNote;
  }

  textbox.dispatchEvent(new Event('input', { bubbles: true }));
  textbox.dispatchEvent(new Event('change', { bubbles: true }));

  // Step 5: Wait for Send button to become enabled, then click
  // Re-query dialog in case it was replaced
  const noteDialog = findDialogByHeading('invitation') || dialog;
  const sendBtn = await waitFor(() => {
    for (const btn of noteDialog.querySelectorAll('button')) {
      const text = btn.textContent.trim().toLowerCase();
      if ((text === 'send' || text === 'send invitation') && !btn.disabled) {
        return btn;
      }
    }
    return null;
  }, 5000);

  if (!sendBtn) {
    return { success: false, error: "Send button not found or did not enable — note may not have been entered correctly" };
  }

  sendBtn.click();
  await delay(500);

  return { success: true };
}
