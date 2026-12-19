// The pin: a link that freezes which copy of the datasets a page reads, and
// the banner that says you are reading a frozen one.
//
// Two halves of one promise. "Copy link" hands over a URL that will show these
// numbers however long from now, which it can only do by naming the commit the
// data came from; and a page opened from such a link has to say so, because a
// reader who follows one into frozen data and is not told will read it as
// today's. The way back out is a link, not an instruction.
//
// The commit is asked of GitHub only when somebody asks for a link -- nothing
// leaves the browser until a reader wants something that needs it -- and asked
// once, because the datasets cannot change under a page that has already
// loaded them, so a second click is not a second question and the sixty an
// hour GitHub allows are spent on readers rather than on clicks.

import { newestDataCommit } from "./snapshot.js";

const IDLE = "Copy link";

/**
 * Wire a "Copy link" button.
 *
 * `search` is asked for the query string at the moment of the click, with the
 * commit to pin to, because what the page is showing is not what it was
 * showing when the button was wired.
 *
 * @param {object} button
 * @param {{search: (commit: string|null) => string, commit?: string|null,
 *          find?: () => Promise<string>}} options
 */
export function installCopyLink(button, { search, commit = null, find = newestDataCommit } = {}) {
  let pinned = commit;
  let saying = 0;

  button.addEventListener("click", async () => {
    // A browser does not raise a click on a disabled button; the page disables
    // this one while it has nothing linkable to offer, and again for as long
    // as a click of its own is still being answered.
    if (button.disabled) return;
    clearTimeout(saying);
    button.disabled = true;
    button.textContent = "Copying";
    let done = "Copied";
    if (!pinned) {
      try {
        pinned = await find();
      } catch {
        // The link still works and still carries the view, so it is worth
        // having; what it cannot do is promise the data. Saying which of the
        // two happened is the whole difference between a link and a trap.
        done = "Copied, not pinned";
      }
    }
    try {
      await navigator.clipboard.writeText(
        `${location.origin}${location.pathname}${search(pinned)}`,
      );
      button.textContent = done;
    } catch {
      // Clipboard access can be refused, and silently doing nothing would look
      // like a broken button.
      button.textContent = "Copy failed";
    }
    button.disabled = false;
    saying = setTimeout(() => { button.textContent = IDLE; }, 1800);
  });
}

/**
 * Say that this page is pinned, and offer the way out, or leave the banner
 * hidden when it is reading what is published now.
 *
 * @param {object} banner
 * @param {{commit: string|null, host?: string}} source
 * @param {string} through the last day the pinned data holds
 */
export function showPinned(banner, source, through) {
  if (!source || !source.commit) return false;
  banner.hidden = false;
  const live = new URL(location.href);
  live.searchParams.delete("data");
  banner.innerHTML = "";
  banner.append(
    `This page is pinned to the data as it stood at commit ${source.commit}, `
    + `which ends on ${through}. Served by ${source.host}. `,
  );
  const link = document.createElement("a");
  link.href = `${live.pathname}${live.search}`;
  link.textContent = "See it with the current data";
  banner.append(link);
  banner.append(".");
  return true;
}
