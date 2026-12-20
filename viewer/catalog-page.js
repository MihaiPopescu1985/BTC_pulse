// The catalogue, drawn from `datasets/catalog.json`.
//
// Everything on this page comes out of that file. Nothing is written here that
// the catalogue does not say, because the catalogue is what `datagen` wrote
// beside the data and this page is only a way of reading it: a sentence typed
// here would be a second description of the datasets, free to drift from the
// one published with them.
//
// The front door links here rather than listing the datasets itself, for the
// same reason.

import { datasetUrl, fetchJson } from "./data.js";
import { installTheme } from "./theme.js";

/** The fragment that addresses one dataset's panel: `daily_price.json` becomes
 * `daily_price`.
 *
 * Taken from the file name rather than invented, so a dataset's address on
 * this page is the name it already has everywhere else -- and so the retired
 * site's `daily_price.html` can redirect to the entry for the file it used to
 * draw, rather than to the top of the catalogue. An invented slug would be a
 * second name for a thing that has one.
 */
export function anchorFor(file) {
  return file.replace(/\.json$/, "");
}

/** A heading and a block under it, which is most of this page. */
function section(title, node) {
  const wrap = document.createElement("div");
  wrap.className = "entry";
  const heading = document.createElement("h3");
  heading.textContent = title;
  wrap.append(heading, node);
  return wrap;
}

function paragraph(text, className) {
  const node = document.createElement("p");
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

function list(items, render) {
  const node = document.createElement("ul");
  for (const item of items) {
    const row = document.createElement("li");
    render(row, item);
    node.append(row);
  }
  return node;
}

/** An address, shown whole: a reader is here to copy it. */
function address(label, url, { link = false } = {}) {
  const row = document.createElement("p");
  row.className = "address";
  const what = document.createElement("span");
  what.className = "what";
  what.textContent = label;
  const code = document.createElement("code");
  code.textContent = url;
  if (link) {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.append(code);
    row.append(what, anchor);
  } else {
    row.append(what, code);
  }
  return row;
}

function fields(entry) {
  return list(entry.fields, (row, field) => {
    const name = document.createElement("code");
    name.textContent = field.name;
    const unit = document.createElement("span");
    unit.className = "unit";
    unit.textContent = field.unit;
    row.append(name, unit, document.createTextNode(` ${field.what}`));
  });
}

function draw(entry) {
  const panel = document.createElement("div");
  panel.className = "panel dataset";
  panel.id = anchorFor(entry.file);

  const title = document.createElement("h2");
  title.textContent = entry.title;
  panel.append(title);

  const { first_day: first, last_day: last, days } = entry.coverage;
  panel.append(paragraph(
    days === 0 ? "no days yet"
      : `${new Intl.NumberFormat("en-GB").format(days)} days, ${first} to ${last}`,
    "cover",
  ));

  panel.append(paragraph(entry.meaning));
  panel.append(paragraph(entry.shape, "note"));

  panel.append(address("Live", entry.urls.live, { link: true }));
  panel.append(address("Pinned to a commit", entry.urls.pinned));

  panel.append(section("Columns", fields(entry)));
  panel.append(section("Days and times", paragraph(
    `${entry.timezone}. ${entry.day_boundary}`,
  )));
  panel.append(section("Where it comes from", paragraph(entry.source)));
  panel.append(section("How it is checked", paragraph(
    entry.verification.tool
      ? `${entry.verification.compares} (${entry.verification.tool})`
      : entry.verification.compares,
  )));
  panel.append(section("Worth knowing", list(entry.surprises, (row, text) => {
    row.textContent = text;
  })));

  if (entry.notable_days.length > 0) {
    panel.append(section("Days that look odd", list(entry.notable_days, (row, note) => {
      const day = document.createElement("strong");
      day.textContent = note.day;
      row.append(day, document.createTextNode(` ${note.note}`));
    })));
  }

  const terms = document.createElement("p");
  terms.className = "terms";
  terms.textContent = entry.license_note
    ? `${entry.license}. ${entry.license_note}`
    : `${entry.license}. Use it for anything; citation is requested, not required.`;
  panel.append(terms);

  return panel;
}

// In a browser this runs; imported under `node --test` there is no document,
// so the module loads cleanly and `anchorFor` above is tested directly. The
// drawing below is wiring, and is checked by opening the page.
if (typeof document !== "undefined") {
  installTheme(document.getElementById("theme"));
  const where = document.getElementById("datasets");
  const problem = document.getElementById("problem");

  try {
    const catalogue = await fetchJson(datasetUrl("catalog.json"));
    document.getElementById("about").textContent = catalogue.about;
    document.getElementById("how-chosen").textContent = catalogue.notable_days_how_chosen;
    for (const entry of catalogue.datasets) where.append(draw(entry));

    // The panels do not exist when the browser first reads the fragment, so a
    // link to one would land at the top of the page and look broken. This is
    // the one place that has to be done by hand on a page drawn after load,
    // and it is done straight after the append rather than on a later frame:
    // `scrollIntoView` forces the layout it needs, so there is nothing to
    // wait for. Measured both ways, to the same pixel.
    const wanted = location.hash.slice(1);
    if (wanted) document.getElementById(wanted)?.scrollIntoView();
  } catch (failure) {
    problem.hidden = false;
    problem.textContent = `The catalogue could not be read: ${failure.message} `
      + "Refreshing the page tries again.";
  }
}
