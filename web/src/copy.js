// @ts-check
/**
 * Copy buttons for code blocks: the site's only script.
 *
 * Every code block ships a hidden copy button. This script reveals the buttons
 * where the browser can write to the clipboard, and copies a block's exact
 * lines, one per line, as selecting the text would. Without the script the
 * buttons stay hidden and the text can still be selected and copied.
 */

const COPIED_FOR_MS = 1600;

if (navigator.clipboard && window.isSecureContext) {
  const status = document.createElement("p");
  status.className = "visually-hidden";
  status.setAttribute("role", "status");
  document.body.append(status);

  /** @type {WeakMap<HTMLButtonElement, number>} */
  const timers = new WeakMap();

  for (const button of document.querySelectorAll("button.copy")) {
    if (!(button instanceof HTMLButtonElement)) continue;
    const label = button.getAttribute("aria-label") ?? "Copy";
    button.hidden = false;
    button.addEventListener("click", async () => {
      const block = button.closest("pre");
      if (!block) return;
      const text = [...block.querySelectorAll(".ln")].map((line) => line.textContent).join("\n");
      let message = "Copied to the clipboard";
      try {
        await navigator.clipboard.writeText(text);
        button.dataset.state = "copied";
        button.setAttribute("aria-label", "Copied");
      } catch {
        message = "Could not copy; select the text instead";
        button.dataset.state = "failed";
      }
      status.textContent = message;
      clearTimeout(timers.get(button));
      timers.set(
        button,
        window.setTimeout(() => {
          delete button.dataset.state;
          button.setAttribute("aria-label", label);
          status.textContent = "";
        }, COPIED_FOR_MS),
      );
    });
  }
}
