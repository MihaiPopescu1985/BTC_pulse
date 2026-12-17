import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { KEY, installTheme, readChoice, systemTheme, themeNow } from "../theme.js";
import { PAGES } from "./helpers/page.js";

const button = () => ({
  textContent: "",
  attrs: {},
  listeners: {},
  setAttribute(name, value) { this.attrs[name] = value; },
  addEventListener(name, fn) { this.listeners[name] = fn; },
  click() { this.listeners.click?.(); },
  pressed() { return this.attrs["aria-pressed"]; },
});

const root = (theme) => ({ dataset: theme === undefined ? {} : { theme } });

const view = (dark) => {
  const listeners = [];
  return {
    matchMedia: (media) => ({
      media,
      matches: dark,
      addEventListener: (unused, fn) => listeners.push(fn),
    }),
    /** The reader changed their system setting while the page was open. */
    systemChanged() { listeners.forEach((fn) => fn()); },
  };
};

const store = (initial = {}) => {
  const held = new Map(Object.entries(initial));
  return {
    held,
    getItem: (key) => (held.has(key) ? held.get(key) : null),
    setItem: (key, value) => held.set(key, value),
  };
};

const refuses = {
  getItem() { throw new Error("storage is disabled"); },
  setItem() { throw new Error("storage is disabled"); },
};

// --- what is on the screen ---------------------------------------------------

// The bug: with no attribute the system decides, so the attribute alone cannot
// answer this, and reading it alone made the first press do nothing visible.
test("with nothing forced, what is showing is what the system asks for", () => {
  assert.equal(themeNow({ root: root(), view: view(true) }), "dark");
  assert.equal(themeNow({ root: root(), view: view(false) }), "light");
});

test("a forced mode is what is showing, whatever the system asks for", () => {
  assert.equal(themeNow({ root: root("light"), view: view(true) }), "light");
  assert.equal(themeNow({ root: root("dark"), view: view(false) }), "dark");
});

test("a system that cannot be asked is taken as light", () => {
  assert.equal(systemTheme({}), "light");
  assert.equal(systemTheme(undefined), "light");
});

// --- the button ---------------------------------------------------------------

test("on a dark machine the button offers light, before anything is pressed", () => {
  const press = button();
  installTheme(press, () => {}, { root: root(), view: view(true), storage: store() });
  assert.equal(press.textContent, "Light");
  assert.equal(press.pressed(), "true");
});

test("on a light machine it offers dark", () => {
  const press = button();
  installTheme(press, () => {}, { root: root(), view: view(false), storage: store() });
  assert.equal(press.textContent, "Dark");
  assert.equal(press.pressed(), "false");
});

// The press that did nothing: the page was already dark and this turned dark on.
test("one press on a dark machine switches to light, not to dark again", () => {
  const press = button();
  const where = root();
  installTheme(press, () => {}, { root: where, view: view(true), storage: store() });
  press.click();
  assert.equal(where.dataset.theme, "light");
  assert.equal(press.textContent, "Dark");
});

test("one press on a light machine switches to dark", () => {
  const press = button();
  const where = root();
  installTheme(press, () => {}, { root: where, view: view(false), storage: store() });
  press.click();
  assert.equal(where.dataset.theme, "dark");
  assert.equal(press.textContent, "Light");
});

test("pressing twice comes back to where it started", () => {
  const press = button();
  const where = root();
  installTheme(press, () => {}, { root: where, view: view(true), storage: store() });
  press.click();
  press.click();
  assert.equal(where.dataset.theme, "dark");
  assert.equal(press.textContent, "Light");
});

test("the page is told to redraw what holds resolved colours", () => {
  const press = button();
  let redrawn = 0;
  installTheme(press, () => { redrawn += 1; }, { root: root(), view: view(false), storage: store() });
  press.click();
  assert.equal(redrawn, 1);
});

// --- keeping it ----------------------------------------------------------------

// A reader who picks a side means it for the site, not for the page they
// happened to be on when they pressed it.
test("the choice is kept, so the next page opens on it", () => {
  const press = button();
  const kept = store();
  installTheme(press, () => {}, { root: root(), view: view(true), storage: kept });
  press.click();
  assert.equal(kept.getItem(KEY), "light");
});

test("a kept choice is read back", () => {
  assert.equal(readChoice(store({ [KEY]: "dark" })), "dark");
  assert.equal(readChoice(store()), null);
  assert.equal(readChoice(store({ [KEY]: "mauve" })), null, "not a side this site has");
});

// Reading storage throws outright in some privacy modes, and a reader who
// cannot be remembered still gets a switch that works on the page they are on.
test("a browser that refuses storage still switches", () => {
  const press = button();
  const where = root();
  assert.equal(readChoice(refuses), null);
  installTheme(press, () => {}, { root: where, view: view(false), storage: refuses });
  press.click();
  assert.equal(where.dataset.theme, "dark");
  assert.equal(press.textContent, "Light");
});

// --- following the system --------------------------------------------------------

test("a reader who never pressed follows the system when it changes", () => {
  const press = button();
  const screen = view(false);
  installTheme(press, () => {}, { root: root(), view: screen, storage: store() });
  assert.equal(press.textContent, "Dark");
  screen.matchMedia = (media) => ({ media, matches: true, addEventListener: () => {} });
  screen.systemChanged();
  assert.equal(press.textContent, "Light", "the button still has to say the truth");
});

test("a reader who chose is not overruled by the system changing", () => {
  const press = button();
  const where = root("light");
  const screen = view(false);
  installTheme(press, () => {}, { root: where, view: screen, storage: store({ [KEY]: "light" }) });
  screen.systemChanged();
  assert.equal(where.dataset.theme, "light");
  assert.equal(press.textContent, "Dark");
});

// --- before the first paint --------------------------------------------------------

/* A deferred module runs after the page is drawn, so a kept choice applied
 * there shows the wrong theme for a frame and then corrects it. */

const BOOT = readFileSync(new URL("../theme-boot.js", import.meta.url), "utf8");

const boot = (saved) => {
  const element = { dataset: {} };
  const previous = [globalThis.document, globalThis.localStorage];
  globalThis.document = { documentElement: element };
  globalThis.localStorage = saved === "throws" ? refuses : store(saved ? { [KEY]: saved } : {});
  try {
    new Function(BOOT)();
  } finally {
    [globalThis.document, globalThis.localStorage] = previous;
  }
  return element.dataset.theme;
};

test("the kept choice is on the document before anything is drawn", () => {
  assert.equal(boot("dark"), "dark");
  assert.equal(boot("light"), "light");
});

test("with no choice kept, nothing is forced and the system decides", () => {
  assert.equal(boot(null), undefined);
  assert.equal(boot("mauve"), undefined);
});

test("a browser that refuses storage is not an error on every page load", () => {
  assert.doesNotThrow(() => boot("throws"));
});

test("every page that carries the switch restores the choice before painting", () => {
  for (const page of PAGES) {
    const html = readFileSync(new URL(`../${page}`, import.meta.url), "utf8");
    const head = html.slice(0, html.indexOf("</head>"));
    assert.match(head, /<script src="theme-boot\.js"><\/script>/, page);
    assert.doesNotMatch(
      head,
      /<script[^>]*src="theme-boot\.js"[^>]*(defer|type="module")/,
      `${page}: the boot script must not be deferred`,
    );
  }
});
