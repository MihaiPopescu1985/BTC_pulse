// Which commit the datasets on this site came from.
//
// A file cannot name the commit that contains it: the sha does not exist until
// the commit is made. So the page does not know, and cannot be told at build
// time -- there is no build. It asks GitHub, and only when a reader asks for a
// link, which is the same bargain as the video facade: nothing leaves the
// browser until somebody wants something that needs it.
//
// The answer is the newest commit that touched `datasets/`, which is the one
// whose files this site is serving. Unauthenticated, so sixty questions an
// hour from one address, shared by everyone behind it -- a reason to ask once
// per page and remember, and a reason the caller must cope with being refused.

import { DataError, fetchJson, REPO } from "./data.js";

// A full sha, not the short form: this one goes into a link that has to still
// resolve years from now, and an abbreviation is only unique until it is not.
const SHA = /^[0-9a-f]{40}$/;

/** The question: the newest commit touching `datasets/`, and nothing else. */
export function commitsUrl(repo = REPO) {
  return `https://api.github.com/repos/${repo}/commits?path=datasets&per_page=1`;
}

/**
 * The commit the live datasets came from.
 *
 * Throws rather than returning null: every way this fails -- offline, rate
 * limited, a repository that has no such path -- ends with a link that cannot
 * be pinned, and the button has to say so instead of handing over a link that
 * looks pinned and is not.
 *
 * @param {{read?: (url: string) => Promise<unknown>, repo?: string}} options
 * @returns {Promise<string>} the full 40-character sha
 */
export async function newestDataCommit({ read = fetchJson, repo = REPO } = {}) {
  const payload = await read(commitsUrl(repo));
  if (!Array.isArray(payload) || payload.length === 0) {
    throw new DataError("GitHub named no commit for datasets/.");
  }
  const sha = payload[0]?.sha;
  if (typeof sha !== "string" || !SHA.test(sha)) {
    throw new DataError(`GitHub answered with "${sha}", which is not a commit.`);
  }
  return sha;
}
