"""Write the catalogue as a page, from the catalogue this package publishes.

The catalogue describes data that moves every hour, and the description moves
with it: a day's coverage, a new odd day. A page that fetched the JSON and drew
it in the reader's browser said nothing to a reader that runs no scripts, and
most of what reads the web now runs none. So the page is written here, beside
the file it states, and committed with it -- which is also why it is written
here rather than anywhere else: a second author would be a second description,
free to drift from the one published with the data.

Nothing on the page is typed that the catalogue says. Every figure, every
sentence about a dataset and every address is read out of it, so a page that
disagrees with the catalogue is a page this module could not have written --
which is what the test that regenerates it checks.

The one thing taken from elsewhere is the site header, lifted from the
dashboard rather than copied, so that a nav entry added there arrives here
without anybody remembering this file.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path
from typing import Any

from datagen import catalog, structured_data
from datagen.paths import CATALOG_PAGE, HEADER_SOURCE
from datagen.validation import replace_atomically

TITLE = "The data — BTC Pulse"
DESCRIPTION = (
    "What each BTC_pulse dataset holds: its columns and their units, its "
    "coverage, how it is checked against a node, its licence, and the days "
    "that look odd."
)

#: Which nav entry the page is. The header is lifted whole, so this is the one
#: thing in it that has to be moved: every page marks itself and no other.
HERE = "catalog.html"

#: Where this page is served from, in full.
#:
#: A `Dataset` block is read by something that has not arrived yet, so every
#: address in it is absolute. The catalogue already publishes this host, as the
#: live address of the data, so it is taken from there rather than stated a
#: second time: one of them changing alone is then impossible rather than
#: merely unlikely.
SITE = catalog.LIVE_BASE.removesuffix("/datasets") + "/"
PAGE_URL = f"{SITE}viewer/{HERE}"

#: Said on the page itself, because a reader looking at a figure should be able
#: to see where it came from without being told elsewhere.
SOURCE_NOTE = (
    "Everything below is written from "
    '<a href="../datasets/catalog.json"><code>datasets/catalog.json</code></a>, '
    "which <code>datagen</code> writes beside the data each time it publishes, "
    "and this page with it."
)

HEADING = "The data"
ODD_DAYS_HEADING = "How the odd days were chosen"

ARCHIVE_HEADING = "Citing a day rather than a file"

#: Why there are two ways to pin the data, and what each is for. The addresses
#: above pin bytes; this pins a day, and it is the one that keeps working if
#: the repository is ever moved, renamed or taken down.
ARCHIVE_NOTE = (
    "Every release of this project is archived with a DOI: a dated snapshot of "
    "the whole repository, which does not change again and is held somewhere "
    "that outlives it. Cite the DOI when you are citing the work, and a commit "
    "when you are citing a number -- the DOI names a day, a commit names the "
    "bytes. The link below always resolves to the most recent release."
)


def _text(value: Any) -> str:
    """One piece of text, escaped for a text node.

    Only the three characters that mean something there. Escaping the quotes as
    well is harmless to a browser and makes the committed file unreadable to
    the person checking it against the catalogue, which is most of what this
    page is for.
    """
    return escape(str(value), quote=False)


def anchor_for(file: str) -> str:
    """The fragment that addresses one dataset's section: ``daily_price``.

    Taken from the file name rather than invented, so a dataset's address on
    this page is the name it already has everywhere else -- and so the retired
    site's ``daily_price.html`` can redirect to the section for the file it
    used to draw rather than to the top of the page.
    """
    return re.sub(r"\.json$", "", file)


def _days(coverage: dict[str, Any]) -> str:
    days = coverage["days"]
    if days == 0:
        return "no days yet"
    return f"{days:,} days, {coverage['first_day']} to {coverage['last_day']}"


def _checked(verification: dict[str, Any]) -> str:
    compares = verification["compares"]
    tool = verification.get("tool")
    return f"{compares} ({tool})" if tool else compares


def _terms(entry: dict[str, Any]) -> str:
    note = entry.get("license_note")
    if note:
        return f"{entry['license']}. {note}"
    return f"{entry['license']}. Use it for anything; citation is requested, not required."


def _lines(*parts: str) -> str:
    return "\n".join(parts)


def _section(title: str, body: str) -> str:
    return _lines(
        '      <div class="entry">',
        f"        <h3>{_text(title)}</h3>",
        body,
        "      </div>",
    )


def _bullets(items: list[str]) -> str:
    rows = [f"          <li>{item}</li>" for item in items]
    return _lines("        <ul>", *rows, "        </ul>")


def _address(label: str, url: str, *, link: bool) -> str:
    shown = f"<code>{_text(url)}</code>"
    if link:
        shown = f'<a href="{escape(url, quote=True)}">{shown}</a>'
    return (
        f'      <p class="address"><span class="what">{_text(label)}</span>'
        f"{shown}</p>"
    )


def _panel(entry: dict[str, Any], *, archive: str) -> str:
    fields = [
        f"<code>{_text(field['name'])}</code>"
        f"<span class=\"unit\">{_text(field['unit'])}</span> {_text(field['what'])}"
        for field in entry["fields"]
    ]
    parts = [
        f'    <div class="panel dataset" id="{escape(anchor_for(entry["file"]), quote=True)}">',
        f"      <h2>{_text(entry['title'])}</h2>",
        f'      <p class="cover">{_text(_days(entry["coverage"]))}</p>',
        f"      <p>{_text(entry['meaning'])}</p>",
        f'      <p class="note">{_text(entry["shape"])}</p>',
        _address("Live", entry["urls"]["live"], link=True),
        _address("Pinned to a commit", entry["urls"]["pinned"], link=False),
        # Said in the prose because the markup below says it too, and markup
        # that states what the page does not is the drift this page exists to
        # avoid. The series this project licenses nothing over has no copy
        # anywhere, so it shows no such line.
        *[_address(f"Also on {mirror['host']}", mirror["url"], link=True)
          for mirror in entry["mirrors"]],
        _section("Columns", _bullets(fields)),
        _section("Days and times", "        <p>"
                 f"{_text(entry['timezone'])}. {_text(entry['day_boundary'])}</p>"),
        _section("Where it comes from", f"        <p>{_text(entry['source'])}</p>"),
        _section("How it is checked",
                 f"        <p>{_text(_checked(entry['verification']))}</p>"),
        _section("Worth knowing",
                 _bullets([_text(said) for said in entry["surprises"]])),
    ]
    if entry["notable_days"]:
        parts.append(_section("Days that look odd", _bullets([
            f"<strong>{_text(note['day'])}</strong> {_text(note['note'])}"
            for note in entry["notable_days"]
        ])))
    parts.append(f'      <p class="terms">{_text(_terms(entry))}</p>')
    # The same dataset said again, for a reader that indexes rather than reads.
    # It sits inside the panel it describes so the two cannot be moved apart,
    # and it carries no claim the prose above it has not already made.
    parts.append(structured_data.block(
        structured_data.dataset_node(
            entry,
            page_url=PAGE_URL,
            anchor=anchor_for(entry["file"]),
            archive=archive,
        ),
        indent="      ",
    ))
    parts.append("    </div>")
    return _lines(*parts)


def header(source: str | Path = HEADER_SOURCE, *, here: str = HERE) -> str:
    """The site header, taken from a page that already carries it.

    Copying it would make this the sixth place the nav is written, and the one
    nobody edits by hand -- so it is read, and the entry that marks the page
    you are on is moved to this page's own.
    """
    markup = Path(source).read_text(encoding="utf-8")
    found = re.search(r'[ \t]*<header class="site">.*?</header>', markup, re.DOTALL)
    if found is None:
        raise ValueError(f"{source} carries no site header to take")
    lifted = found.group(0).replace(' aria-current="page"', "")
    marked = lifted.replace(f'<a href="{here}">', f'<a href="{here}" aria-current="page">')
    if marked == lifted:
        raise ValueError(f"{source}'s header has no entry for {here}")
    return marked


def render(catalogue: dict[str, Any], *, source: str | Path = HEADER_SOURCE) -> str:
    """The whole page, as the file it is written to."""
    panels = [
        _panel(entry, archive=catalogue["archive"])
        for entry in catalogue["datasets"]
    ]
    return _lines(
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{_text(TITLE)}</title>",
        f'  <meta name="description" content="{escape(DESCRIPTION, quote=True)}">',
        # Relative, like every other link committed into a page here: the site
        # is served from `/` locally and `/BTC_pulse/` on the host, and a
        # canonical that is wrong in one of them is worse than none.
        f'  <link rel="canonical" href="{escape(HERE, quote=True)}">',
        '  <link rel="stylesheet" href="catalog.css">',
        '  <script src="theme-boot.js"></script>',
        "</head>",
        "<body>",
        '  <div class="page">',
        header(source),
        "",
        f"    <h1>{_text(HEADING)}</h1>",
        f'    <p class="lede">{_text(catalogue["about"])}</p>',
        f'    <p class="note">{SOURCE_NOTE}</p>',
        "",
        *[f"{panel}\n" for panel in panels],
        f"    <h2>{_text(ODD_DAYS_HEADING)}</h2>",
        f'    <p class="note">{_text(catalogue["notable_days_how_chosen"])}</p>',
        "",
        f"    <h2>{_text(ARCHIVE_HEADING)}</h2>",
        f'    <p class="note">{_text(ARCHIVE_NOTE)}</p>',
        _address("Every release", catalogue["archive"], link=True),
        "  </div>",
        "",
        # The page states itself; the one script is the switch in the header,
        # which cannot be stated by markup.
        '  <script type="module" src="theme-switch.js"></script>',
        "</body>",
        "</html>",
        "",
    )


def publish(
    path: str | Path = CATALOG_PAGE,
    *,
    catalogue: dict[str, Any] | None = None,
    source: str | Path = HEADER_SOURCE,
) -> str:
    """Write the page, and return what was written."""
    page = render(catalog.load() if catalogue is None else catalogue, source=source)
    replace_atomically(Path(path), page)
    return page


def main() -> None:
    """Write the page from the catalogue that is committed now."""
    publish()
    print(f"the catalogue page is written to {CATALOG_PAGE}")


if __name__ == "__main__":
    main()
