// @ts-check
/**
 * The terminal on the home page, made interactive: a replay of the real
 * session that scripts/capture_session.py captured. Press Enter to run the
 * next command, or type it; each command prints exactly what the CLI printed
 * then, taken from the transcript already in the page. Nothing runs in the
 * browser, and without this script the whole transcript stays on the page.
 *
 * Like a shell: Tab or the right arrow completes the next command, the up and
 * down arrows walk the history, Ctrl+C abandons a line, Ctrl+L and `clear`
 * clear the screen, and `help` lists the commands in the recording.
 */

const TYPE_CHARACTERS_PER_FRAME = 2;
const RUN_DELAY_MS = 120;
// As in scripts/code.mjs: short words never break, and indents hang.
const SHORT_WORD = 24;
const MAX_INDENT = 40;

const figure = document.querySelector("figure.session");
const screen = figure?.querySelector("pre.session-body > code");
if (figure instanceof HTMLElement && screen instanceof HTMLElement) start(figure, screen);

/**
 * @param {HTMLElement} figure the terminal window, which scrolls
 * @param {HTMLElement} screen the lines of the transcript
 */
function start(figure, screen) {
  /** @type {Array<{ command: string, words: string[], output: Element[] }>} */
  const steps = [];
  for (const line of screen.querySelectorAll(":scope > .ln")) {
    if (line.classList.contains("session-in")) {
      const command = clean(line.textContent ?? "");
      steps.push({ command, words: words(command) ?? [], output: [] });
    } else {
      steps.at(-1)?.output.push(line);
    }
  }
  if (!steps.length) return;

  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  /** @type {string[]} */
  const history = [];
  let historyAt = 0;
  let next = 0;
  let busy = false;
  let typing = 0;

  const form = document.createElement("form");
  form.className = "session-prompt";
  const label = document.createElement("label");
  label.className = "visually-hidden";
  label.htmlFor = "session-command";
  label.textContent = "Command";
  const input = document.createElement("input");
  input.id = "session-command";
  input.type = "text";
  input.autocomplete = "off";
  input.spellcheck = false;
  input.enterKeyHint = "go";
  input.setAttribute("autocapitalize", "off");
  input.setAttribute("autocorrect", "off");
  form.append(label, input);
  const status = document.createElement("p");
  status.className = "visually-hidden";
  status.setAttribute("aria-live", "polite");
  figure.append(form, status);
  figure.dataset.live = "";
  screen.replaceChildren();
  note("A replay of a real session. Press Enter to run the next command, or type it; help lists them.");
  settle();

  /** @param {string} text @param {string} kind */
  function print(text, kind) {
    show([codeLine(text, kind)]);
  }

  /** @param {string} text */
  function note(text) {
    print(`# ${text}`, "note");
  }

  /** @param {Element[]} lines */
  function show(lines) {
    for (const line of lines) {
      if (screen.lastChild) screen.append("\n");
      screen.append(line);
    }
  }

  // The window scrolls to the newest line, as a terminal does, and is a
  // keyboard stop exactly when it has something to scroll.
  function settle() {
    input.placeholder = next < steps.length ? `${steps[next].command}  \u21b5` : "Press Enter to replay";
    figure.scrollTop = figure.scrollHeight;
    if (figure.scrollHeight > figure.clientHeight) figure.tabIndex = 0;
    else figure.removeAttribute("tabindex");
  }

  /** @param {string} typed */
  function run(typed) {
    const command = clean(typed).replace(/^\$\s+/, "");
    input.value = "";
    if (command && history.at(-1) !== command) history.push(command);
    historyAt = history.length;
    if (!command) {
      if (next < steps.length) type(steps[next].command);
      else replay();
      return;
    }
    if (command === "clear") {
      screen.replaceChildren();
      settle();
      return;
    }
    print(command, "in");
    const given = words(command);
    const at = given ? steps.findIndex((step) => same(step.words, given)) : -1;
    if (command === "help") {
      note("The commands in this recording, in order:");
      for (const step of steps) note(`  ${step.command}`);
      note("Each prints what Diarist printed when it was recorded.");
    } else if (at === next) {
      busy = true;
      const step = steps[next];
      next += 1;
      setTimeout(
        () => {
          show(step.output.map((line) => line.cloneNode(true)).filter((node) => node instanceof Element));
          if (next === steps.length) note("End of the recording. Press Enter to replay it.");
          status.textContent = `${step.output.length} lines printed.`;
          busy = false;
          settle();
        },
        reduced.matches ? 0 : RUN_DELAY_MS,
      );
      settle();
      return;
    } else if (at > next) {
      note(`Run ${steps[next].command} first: the replay keeps the recorded order.`);
    } else if (at >= 0) {
      note("Already run in this replay. Type clear to tidy the screen, or press Enter to go on.");
    } else {
      note("Not in this recording, so nothing ran. Press Enter for the next command, or type help.");
    }
    status.textContent = "";
    settle();
  }

  function replay() {
    next = 0;
    screen.replaceChildren();
    note("Replaying from the start.");
    settle();
  }

  // Enter on an empty line types the next command, then runs it. Under
  // reduced motion it runs at once.
  /** @param {string} command */
  function type(command) {
    if (reduced.matches) {
      run(command);
      return;
    }
    let shown = 0;
    const tick = () => {
      shown = Math.min(command.length, shown + TYPE_CHARACTERS_PER_FRAME);
      input.value = command.slice(0, shown);
      input.scrollLeft = input.scrollWidth;
      if (shown < command.length) {
        typing = requestAnimationFrame(tick);
      } else {
        typing = 0;
        run(command);
      }
    };
    typing = requestAnimationFrame(tick);
  }

  // A second Enter, or any key, while a command is being typed finishes it.
  function finishTyping() {
    if (!typing) return false;
    cancelAnimationFrame(typing);
    typing = 0;
    run(next < steps.length ? steps[next].command : input.value);
    return true;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (finishTyping() || busy) return;
    run(input.value);
  });

  input.addEventListener("keydown", (event) => {
    if (typing) {
      if (event.key !== "Tab") {
        event.preventDefault();
        finishTyping();
      }
      return;
    }
    const suggestion = next < steps.length ? steps[next].command : "";
    const atEnd = input.selectionStart === input.value.length;
    if ((event.key === "Tab" || (event.key === "ArrowRight" && atEnd)) && !event.shiftKey && suggestion.startsWith(input.value) && input.value !== suggestion) {
      // Complete only when that changes the line; otherwise Tab moves on.
      event.preventDefault();
      input.value = suggestion;
    } else if (event.key === "ArrowUp" && history.length) {
      event.preventDefault();
      historyAt = Math.max(0, historyAt - 1);
      input.value = history[historyAt];
    } else if (event.key === "ArrowDown" && history.length) {
      event.preventDefault();
      historyAt = Math.min(history.length, historyAt + 1);
      input.value = history[historyAt] ?? "";
    } else if (event.ctrlKey && event.key === "c" && input.selectionStart === input.selectionEnd) {
      event.preventDefault();
      print(`${input.value}^C`, "in");
      input.value = "";
      settle();
    } else if (event.ctrlKey && event.key === "l") {
      event.preventDefault();
      screen.replaceChildren();
      settle();
    } else if (event.key === "Escape") {
      input.value = "";
    }
  });

  // A click in the window puts the cursor on the prompt, unless it selects
  // text to copy.
  figure.addEventListener("click", () => {
    if (!getSelection()?.toString()) input.focus({ preventScroll: true });
  });

  let resizing = 0;
  addEventListener("resize", () => {
    cancelAnimationFrame(resizing);
    resizing = requestAnimationFrame(settle);
  });
}

/**
 * One line of the transcript, marked up as scripts/code.mjs marks up code: each
 * short word kept whole, a long word broken only after a comma or a bar.
 * @param {string} text
 * @param {string} kind in, out, err or note
 */
function codeLine(text, kind) {
  const line = document.createElement("span");
  line.className = `ln i${Math.min(text.length - text.trimStart().length, MAX_INDENT)} session-${kind}`;
  /** @param {string} piece */
  const keep = (piece) => {
    if (piece.length > SHORT_WORD) return piece;
    const word = document.createElement("span");
    word.className = "nw";
    word.textContent = piece;
    return word;
  };
  for (const part of text.split(/( +)/)) {
    if (!part) continue;
    if (part.startsWith(" ")) line.append(part);
    else if (part.length <= SHORT_WORD) line.append(keep(part));
    else {
      part.split(/(?<=[,|])/).forEach((piece, index) => {
        if (index) line.append(document.createElement("wbr"));
        line.append(keep(piece));
      });
    }
  }
  return line;
}

/**
 * Text as typed: no-break spaces as spaces, invisible joins dropped.
 * @param {string} text
 */
function clean(text) {
  return text.replace(/\u00a0/g, " ").replace(/[\u00ad\u200b\u2060]/g, "").trim();
}

/**
 * The words a POSIX shell would pass, with quotes and backslashes resolved,
 * or null for an unfinished quote.
 * @param {string} text
 * @returns {string[] | null}
 */
function words(text) {
  /** @type {string[]} */
  const found = [];
  /** @type {string | null} */
  let word = null;
  /** @type {string | null} */
  let quote = null;
  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (quote) {
      if (character === quote) quote = null;
      else if (character === "\\" && quote === '"' && index + 1 < text.length) word = `${word ?? ""}${text[++index]}`;
      else word = `${word ?? ""}${character}`;
    } else if (character === "'" || character === '"') {
      quote = character;
      word ??= "";
    } else if (character === "\\" && index + 1 < text.length) {
      word = `${word ?? ""}${text[++index]}`;
    } else if (/\s/.test(character)) {
      if (word !== null) found.push(word);
      word = null;
    } else {
      word = `${word ?? ""}${character}`;
    }
  }
  if (quote) return null;
  if (word !== null) found.push(word);
  return found;
}

/** @param {string[]} left @param {string[]} right */
function same(left, right) {
  return left.length === right.length && left.every((word, index) => word === right[index]);
}
