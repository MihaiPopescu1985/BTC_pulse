// The light/dark switch, which every page has and none should spell out twice.
//
// The choice lives on the document element, where the tokens read it, and
// nowhere else: not in storage, which would need telling the reader about, and
// not in the URL, which is the view and not the reader's eyesight.

/**
 * @param {HTMLElement} button the toggle
 * @param {() => void} changed run after the tokens move, for anything holding
 *   resolved colours rather than reading them
 */
export function installTheme(button, changed = () => {}) {
  button.addEventListener("click", () => {
    const dark = document.documentElement.dataset.theme !== "dark";
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    button.textContent = dark ? "Light" : "Dark";
    button.setAttribute("aria-pressed", String(dark));
    changed();
  });
}
