// One article, built in the browser from a Markdown file and the datasets.
//
// The figures are computed from the data as it stands now, not from the data
// the article was written against. That is the trade 1.6 named: a computed
// number cannot go stale, and the sentence around it can, so the article says
// what it is leaning on and a test watches those statements. What the article
// pins is its *links*: they carry the commit it was written against, so a
// reader can see the charts the author saw.

import { facts, render } from "./article-numbers.js";
import { isSlug, parseArticle, pinLinks } from "./articles.js";
import { fetchText, loadPublished } from "./data.js";
import { installTheme } from "./theme.js";
import { marked } from "./lib/marked.esm.js";

installTheme(document.getElementById("theme"));

const say = (id, text) => { document.getElementById(id).textContent = text; };
const longDay = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

function stop(what) {
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = what;
  say("title", "Not found");
  document.title = "Not found — BTC Pulse";
}

const slug = new URLSearchParams(location.search).get("a");
if (!isSlug(slug)) {
  // The slug becomes a path, so it is checked before it is one, not after.
  stop(slug === null
    ? "This link does not say which article to show."
    : `"${slug}" is not an article.`);
} else {
  const source = await fetchText(`articles/${slug}.md`);
  const { meta, body } = parseArticle(source, `${slug}.md`);
  const published = await loadPublished();

  document.title = `${meta.title} — BTC Pulse`;
  say("title", meta.title);

  const byline = document.getElementById("byline");
  byline.append(`${longDay(meta.date)}. Written against the data as it stood at commit `);
  const code = document.createElement("code");
  code.textContent = meta.data.slice(0, 7);
  byline.append(code, ". ");
  const asThen = document.createElement("a");
  asThen.href = `index.html?data=${meta.data}`;
  asThen.textContent = "See the charts as they were";
  byline.append(asThen, ".");

  // 1.7: nothing is fetched from Google until the reader asks for the video.
  // A still frame would be better than this placeholder and needs a file in
  // the repository; the rule it is keeping is the same either way.
  if (meta.video) {
    const holder = document.getElementById("video");
    holder.hidden = false;
    const frame = document.createElement("div");
    frame.className = "frame";
    const what = document.createElement("p");
    what.className = "what";
    what.textContent = "This article as a video. Nothing is requested from "
      + "YouTube until you press play.";
    const play = document.createElement("button");
    play.type = "button";
    play.textContent = "Play the video";
    play.addEventListener("click", () => {
      const player = document.createElement("iframe");
      player.src = `https://www.youtube-nocookie.com/embed/${meta.video}?autoplay=1`;
      player.title = meta.title;
      player.allow = "accelerometer; autoplay; encrypted-media; picture-in-picture";
      player.allowFullscreen = true;
      frame.replaceWith(player);
    });
    frame.append(what, play);
    holder.append(frame);
  }

  // innerHTML, which is safe only while every article comes from this
  // repository. The day an article arrives from anywhere else, this line is
  // the one to change.
  document.getElementById("prose").innerHTML = pinLinks(
    marked.parse(render(body, facts({ price: published.price, txSize: published.bands }))),
    meta.data,
  );

  say("footnote",
    `Figures computed from the published datasets, which end on `
    + `${published.coverage.through}. Served by ${published.source.host}.`);
}
