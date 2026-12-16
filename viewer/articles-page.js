// The list of articles.
//
// A static host cannot be asked what is in a directory, so the list is a file.
// It is read and checked here rather than trusted: an entry that is wrong
// would otherwise become a link to nothing.
//
// The file holds the published articles and nothing else, so there is no
// filtering to do here: a draft is not in it. The status itself lives in the
// article's own header, and a test holds the two together.

import { articleUrl, readIndex } from "./articles.js";
import { fetchJson } from "./data.js";
import { installTheme } from "./theme.js";

installTheme(document.getElementById("theme"));

const longDay = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const list = document.getElementById("list");
const entries = readIndex(await fetchJson("../articles/index.json"));

if (entries.length === 0) {
  const note = document.getElementById("problem");
  note.hidden = false;
  note.textContent = "There are no articles yet. The charts are on the dashboard in the meantime.";
}

for (const entry of entries) {
  const item = document.createElement("li");

  const when = document.createElement("div");
  when.className = "when";
  when.textContent = longDay(entry.date);

  const heading = document.createElement("h2");
  const link = document.createElement("a");
  link.href = articleUrl(entry.slug);
  // textContent, not innerHTML: a title is a title, even though every one of
  // them comes from this repository today.
  link.textContent = entry.title;
  heading.append(link);

  const summary = document.createElement("p");
  summary.textContent = entry.summary;

  item.append(when, heading, summary);
  list.append(item);
}
