// @ts-check
/**
 * The terminal on the home page, made interactive: a replay of the real
 * session that scripts/capture_session.py captured. Press Enter to run the
 * next command, or type it; each command prints exactly what the CLI printed
 * then, taken from the transcript already in the page. Nothing runs in the
 * browser, and without this script the whole transcript stays on the page.
 *
 * It behaves like a terminal: a block cursor blinks at the prompt and shows
 * the next command as a suggestion, Enter types it out key by key, and the
 * output scrolls in line by line before the next prompt appears. Tab or the
 * right arrow accepts the suggestion, the up and down arrows walk the history,
 * Ctrl+C abandons a line, Ctrl+L and `clear` clear the screen, and `help`
 * lists the commands in the recording. Under reduced motion nothing is typed
 * out or scrolled in, and the cursor does not blink.
 */

// Typing: a key every 10 to 28 ms, a little longer after a space, then a
// pause before Enter, as a person types a command they know.
const KEY_MS = [10, 28];
const SPACE_MS = 30;
const ENTER_MS = 200;
// Output: the first line after the program starts, then one line at a time.
const START_MS = 140;
const LINE_MS = 28;
// The cursor holds still while keys are pressed, then blinks again.
const TYPING_HOLD_MS = 500;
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
  let typing = 0;
  let holding = 0;
  /** @type {{ timer: number, lines: Element[], done: () => void } | null} */
  let running = null;

  // The prompt: what the reader sees is drawn in spans, a block cursor among
  // them; the input under it, with its text made transparent, takes the keys,
  // the focus and the label.
  const form = document.createElement("form");
  form.className = "session-prompt";
  const label = document.createElement("label");
  label.className = "visually-hidden";
  label.htmlFor = "session-command";
  label.textContent = "Command";
  const line = document.createElement("span");
  line.className = "session-line";
  line.setAttribute("aria-hidden", "true");
  const before = document.createElement("span");
  const cursor = document.createElement("span");
  cursor.className = "session-cursor";
  const after = document.createElement("span");
  const hint = document.createElement("span");
  hint.className = "session-hint";
  line.append(before, cursor, after, hint);
  const input = document.createElement("input");
  input.id = "session-command";
  input.type = "text";
  input.autocomplete = "off";
  input.spellcheck = false;
  input.enterKeyHint = "go";
  input.setAttribute("autocapitalize", "off");
  input.setAttribute("autocorrect", "off");
  form.append(label, line, input);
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
    for (const each of lines) {
      if (screen.lastChild) screen.append("\n");
      screen.append(each);
    }
  }

  // The prompt line as typed so far: the cursor sits on the character at the
  // caret, and at the end of the line it rests on the suggestion's first
  // character, with the rest of the suggestion dimmed after it.
  function draw() {
    const value = input.value;
    const at = document.activeElement === input ? (input.selectionEnd ?? value.length) : value.length;
    const suggestion = next < steps.length ? steps[next].command : "";
    const rest = at === value.length && suggestion.startsWith(value) && suggestion !== value ? suggestion.slice(value.length) : "";
    before.textContent = value.slice(0, at);
    if (at < value.length) {
      cursor.textContent = value[at];
      after.textContent = value.slice(at + 1);
      hint.textContent = "";
    } else {
      cursor.textContent = rest ? rest[0] : " ";
      after.textContent = "";
      hint.textContent = rest ? `${rest.slice(1)}  \u21b5` : value || suggestion ? "" : " press Enter to replay";
    }
    cursor.classList.toggle("is-hint", Boolean(rest) && at === value.length);
  }

  // Pressing keys holds the cursor solid; it blinks again once they stop.
  function hold() {
    form.classList.add("is-typing");
    window.clearTimeout(holding);
    holding = window.setTimeout(() => form.classList.remove("is-typing"), TYPING_HOLD_MS);
  }

  // The window scrolls to the newest line, as a terminal does, and is a
  // keyboard stop exactly when it has something to scroll.
  function settle() {
    draw();
    figure.scrollTop = figure.scrollHeight;
    if (figure.scrollHeight > figure.clientHeight) figure.tabIndex = 0;
    else figure.removeAttribute("tabindex");
  }

  // A program's output arrives line by line; the prompt comes back after it.
  /** @param {Element[]} lines @param {() => void} done */
  function stream(lines, done) {
    form.classList.add("is-running");
    if (reduced.matches) {
      show(lines);
      finish(done);
      return;
    }
    const state = { timer: 0, lines: [...lines], done };
    running = state;
    const tick = () => {
      const shown = state.lines.shift();
      if (shown) show([shown]);
      if (state.lines.length) {
        state.timer = window.setTimeout(tick, LINE_MS);
        settle();
      } else {
        running = null;
        finish(done);
      }
    };
    state.timer = window.setTimeout(tick, START_MS);
  }

  // Enter while output is still arriving prints the rest at once.
  function flush() {
    if (!running) return false;
    const state = running;
    window.clearTimeout(state.timer);
    running = null;
    show(state.lines);
    finish(state.done);
    return true;
  }

  /** @param {() => void} done */
  function finish(done) {
    done();
    form.classList.remove("is-running");
    settle();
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
      const step = steps[next];
      next += 1;
      settle();
      stream(
        step.output.map((each) => each.cloneNode(true)).filter((node) => node instanceof Element),
        () => {
          if (next === steps.length) note("End of the recording. Press Enter to replay it.");
          status.textContent = `${step.output.length} lines printed.`;
        },
      );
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

  // Enter on an empty line types the next command out, then presses Enter.
  // Under reduced motion it runs at once.
  /** @param {string} command */
  function type(command) {
    if (reduced.matches) {
      run(command);
      return;
    }
    let shown = 0;
    form.classList.add("is-typing");
    const key = () => {
      shown += 1;
      input.value = command.slice(0, shown);
      input.setSelectionRange(shown, shown);
      draw();
      if (shown < command.length) {
        const [fastest, slowest] = KEY_MS;
        typing = window.setTimeout(key, fastest + Math.random() * (slowest - fastest) + (command[shown - 1] === " " ? SPACE_MS : 0));
      } else {
        typing = window.setTimeout(() => {
          typing = 0;
          hold();
          run(command);
        }, ENTER_MS);
      }
    };
    typing = window.setTimeout(key, KEY_MS[1]);
  }

  // A key pressed while a command is being typed finishes it at once.
  function finishTyping() {
    if (!typing) return false;
    window.clearTimeout(typing);
    typing = 0;
    hold();
    run(next < steps.length ? steps[next].command : input.value);
    return true;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (finishTyping() || flush()) return;
    run(input.value);
  });

  input.addEventListener("keydown", (event) => {
    if (typing) {
      if (event.key !== "Tab" && event.key !== "Shift" && event.key !== "Control" && event.key !== "Alt" && event.key !== "Meta") {
        event.preventDefault();
        finishTyping();
      }
      return;
    }
    hold();
    const suggestion = next < steps.length ? steps[next].command : "";
    const atEnd = input.selectionStart === input.value.length;
    if ((event.key === "Tab" || (event.key === "ArrowRight" && atEnd)) && !event.shiftKey && suggestion.startsWith(input.value) && input.value !== suggestion) {
      // Accept the suggestion only when that changes the line; otherwise Tab
      // moves on, so the prompt never traps the keyboard.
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
      if (!flush()) print(`${input.value}^C`, "in");
      input.value = "";
      settle();
    } else if (event.ctrlKey && event.key === "l") {
      event.preventDefault();
      screen.replaceChildren();
      settle();
    } else if (event.key === "Escape") {
      input.value = "";
    }
    requestAnimationFrame(draw);
  });

  for (const name of ["input", "focus", "blur", "keyup", "mouseup", "select"]) input.addEventListener(name, draw);
  input.addEventListener("input", hold);

  // A click in the window puts the cursor at the end of the prompt, unless it
  // selects text to copy.
  figure.addEventListener("click", () => {
    if (getSelection()?.toString()) return;
    input.focus({ preventScroll: true });
    input.setSelectionRange(input.value.length, input.value.length);
    draw();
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
