/**
 * Auto-submit slash commands on single Enter.
 *
 * Chainlit's command palette selects a command on first Enter,
 * then requires a second Enter to send. This script watches for
 * command selection and auto-submits immediately.
 */
(function () {
  const POLL_MS = 300;

  function getComposer() {
    // Chainlit renders a textarea or contenteditable in the composer
    return (
      document.querySelector("textarea[class*='composer']") ||
      document.querySelector("textarea") ||
      document.querySelector("[contenteditable='true']")
    );
  }

  function getSubmitButton() {
    // The send button is usually inside the composer area
    return (
      document.querySelector("button[data-testid='send-button']") ||
      document.querySelector("button[class*='send']") ||
      // Fallback: find a button near the textarea with an SVG arrow icon
      document.querySelector("form button[type='submit']")
    );
  }

  // Watch the composer for command text that appeared via palette selection
  let lastValue = "";

  function pollAndSubmit() {
    const el = getComposer();
    if (!el) return;

    const val = (el.value || el.textContent || "").trim();

    // If the value just changed to a bare "/command" (no space, no prior typing)
    // that means the palette inserted it — auto-submit
    if (
      val &&
      val !== lastValue &&
      val.startsWith("/") &&
      !val.includes(" ") &&
      val.length > 1
    ) {
      // Small delay to let Chainlit finish updating internal state
      setTimeout(() => {
        const btn = getSubmitButton();
        if (btn) {
          btn.click();
        }
      }, 50);
    }

    lastValue = val;
  }

  setInterval(pollAndSubmit, POLL_MS);
})();
