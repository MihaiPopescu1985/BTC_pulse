import { test } from "node:test";
import assert from "node:assert/strict";

import { DataError } from "../data.js";
import { commitsUrl, newestDataCommit } from "../snapshot.js";

const SHA = "1d757a8206342e15116049ee8c24834ed0a04729";

const answering = (payload) => async () => payload;

test("the question is about datasets/, and asks for one commit", () => {
  const url = commitsUrl("someone/something");
  assert.equal(url, "https://api.github.com/repos/someone/something/commits?path=datasets&per_page=1");
});

test("the repository is the viewer's own by default", () => {
  assert.match(commitsUrl(), /MihaiPopescu1985\/BTC_pulse/);
});

test("the newest commit touching the datasets is the answer", async () => {
  const asked = [];
  const read = async (url) => { asked.push(url); return [{ sha: SHA, commit: {} }]; };
  assert.equal(await newestDataCommit({ read }), SHA);
  assert.deepEqual(asked, [commitsUrl()]);
});

test("a repository with no such path is not a commit", async () => {
  await assert.rejects(
    () => newestDataCommit({ read: answering([]) }),
    (error) => error instanceof DataError && /named no commit/.test(error.message),
  );
});

test("an answer that is not a list is refused", async () => {
  await assert.rejects(
    () => newestDataCommit({ read: answering({ message: "Not Found" }) }),
    (error) => error instanceof DataError,
  );
});

// The short form is unique only until it is not, and this sha goes into a link
// meant to resolve years from now.
test("anything short of a full sha is refused rather than put in a link", async () => {
  for (const sha of [SHA.slice(0, 7), "", null, 12345, `${SHA}f`, SHA.toUpperCase()]) {
    await assert.rejects(
      () => newestDataCommit({ read: answering([{ sha }]) }),
      (error) => error instanceof DataError && /not a commit/.test(error.message),
      `accepted ${JSON.stringify(sha)}`,
    );
  }
});

test("being refused is passed on, not swallowed into a null", async () => {
  const refused = async () => { throw new DataError("403 rate limit exceeded"); };
  await assert.rejects(
    () => newestDataCommit({ read: refused }),
    (error) => error.message === "403 rate limit exceeded",
  );
});
