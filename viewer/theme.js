// The light/dark switch, which every page has and none should spell out twice.
//
// The choice lives on the document element, where the tokens read it. With no
// attribute there, `color-scheme: light dark` hands the decision to the system,
// so the attribute alone cannot say what a reader is looking at -- and asking
// it alone was a bug: on a machine set to dark the page came up dark while this
// code took the missing attribute to mean light, so the first press switched on
// a mode that was already on and nothing visible happened. What is showing is
// the attribute if there is one and the system setting if there is not.
//
// The choice is then kept, because a reader who picks a side means it for the
// site and not for the page they happened to be on. It is kept in localStorage:
// it never leaves the browser, it is not a cookie, and it is read back by
// `theme-boot.js` before the first paint -- which is why that is a blocking
// script in the head and not another import here. A reader who has never
// pressed the button follows the system, including when the system changes
// while they are reading.

export const KEY = "btc-pulse-theme";
const THEMES = ["light", "dark"];
const DARK = "(prefers-color-scheme: dark)";

/** The side the reader chose, or null if they never did. */
export function readChoice(storage = safeStorage()) {
  try {
    const saved = storage?.getItem(KEY) ?? null;
    return THEMES.includes(saved) ? saved : null;
  } catch (ignored) {
    // Reading storage throws outright in some privacy modes. A reader who
    // cannot be remembered still gets a switch that works for this page.
    return null;
  }
}

function keepChoice(theme, storage = safeStorage()) {
  try {
    storage?.setItem(KEY, theme);
  } catch (ignored) {
    // As above: not being able to remember is not a reason to refuse to switch.
  }
}

function safeStorage() {
  try {
    return globalThis.localStorage ?? null;
  } catch (ignored) {
    return null;
  }
}

/** What the system asks for, when the reader has asked for nothing. */
export function systemTheme(view = globalThis) {
  return view?.matchMedia?.(DARK)?.matches ? "dark" : "light";
}

/**
 * What is on the screen: the forced mode if one is forced, the system's
 * otherwise. This is the question the switch has to ask, rather than whether
 * an attribute happens to be set.
 */
export function themeNow({ root = globalThis.document?.documentElement, view = globalThis } = {}) {
  const forced = root?.dataset?.theme;
  return THEMES.includes(forced) ? forced : systemTheme(view);
}

/**
 * @param {HTMLElement} button the toggle
 * @param {() => void} changed run after the tokens move, for anything holding
 *   resolved colours rather than reading them
 */
export function installTheme(button, changed = () => {}, {
  root = globalThis.document?.documentElement,
  view = globalThis,
  storage = safeStorage(),
} = {}) {
  // The button offers the side you are not on, so it says what pressing it
  // does rather than where you already are.
  const label = () => {
    const now = themeNow({ root, view });
    button.textContent = now === "dark" ? "Light" : "Dark";
    button.setAttribute("aria-pressed", String(now === "dark"));
  };

  button.addEventListener("click", () => {
    const next = themeNow({ root, view }) === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    keepChoice(next, storage);
    label();
    changed();
  });

  // Nothing was pressed, so the system still decides and the button has to
  // keep saying the truth when the system changes under it.
  view?.matchMedia?.(DARK)?.addEventListener?.("change", () => {
    if (readChoice(storage) === null) {
      label();
      changed();
    }
  });

  label();
}
