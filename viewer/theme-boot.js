// The reader's choice of light or dark, put on the document before the first
// paint. A deferred module runs after the page is drawn, which shows the wrong
// theme for a frame and then corrects it, so this one script is blocking and
// does nothing else. `theme.js` is the rest of the switch.
(function () {
  try {
    var saved = localStorage.getItem("btc-pulse-theme");
    if (saved === "dark" || saved === "light") {
      document.documentElement.dataset.theme = saved;
    }
  } catch (ignored) {
    // Storage throws outright in some privacy modes; the system setting then
    // decides, which is what happens for a reader who never chose anyway.
  }
})();
