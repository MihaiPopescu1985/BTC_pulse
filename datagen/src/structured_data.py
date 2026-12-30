"""What the catalogue page says to a machine: schema.org `Dataset`, as JSON-LD.

The page already states every dataset in prose that a reader who runs nothing
can read. This states the same things again in the one vocabulary a search
engine indexes datasets by, so that the catalogue can be found by something
that was not told where to look.

Nothing here is typed twice. Every value is read out of the catalogue the page
is written from, so the markup cannot come to describe a coverage, a column or
a licence that the prose beside it has stopped claiming.

Where this departs from what was planned, and why, is in `datagen/README.md`.
"""
from __future__ import annotations

import json
from typing import Any

from . import catalog

#: The context every block declares.
CONTEXT = "https://schema.org/"

#: The project's name, in front of a dataset's own title. "Daily price" names
#: the file inside a catalogue that has already said whose it is; alone in a
#: search engine's index it names nothing.
NAME_PREFIX = "BTC_pulse: "

#: The catalogue itself, as the thing each dataset belongs to.
CATALOG_NAME = "BTC_pulse"

#: A licence is named by a URL that identifies one version. Only a dataset
#: this project may license appears here: the price series has no entry,
#: because this project grants nothing over it and an entry would say
#: otherwise. What is true of it is said in the description instead.
LICENSE_URLS = {
    catalog.CC0: "https://creativecommons.org/publicdomain/zero/1.0/",
}

#: Who made the data: this project, except the file it republishes as somebody
#: else served it. That is not the line the licence draws, because forecasts
#: worked out from the prices are ours to have made and not ours to license.
#: `CITATION.cff` is where the project states its
#: authorship, and a test holds the two together.
CREATOR = {"@type": "Person", "name": "Mihai Popescu"}
SOURCE_CREATOR = {"@type": "Organization", "name": "Binance"}
REPUBLISHED = frozenset({catalog.daily_price.DAILY_PRICE_JSON.name})

#: Every file here is one fetch away, with no account and no key.
FREE = True

#: What a distribution is served as.
ENCODING = "application/json"


def _description(entry: dict[str, Any]) -> str:
    """What the dataset is, in the catalogue's own sentences.

    Three of them, and the licence note when there is one: a description is
    the only property a search engine is guaranteed to show, and it is the
    only place left to say that the price is not ours once `license` has been
    left off.
    """
    parts = [entry["meaning"], entry["shape"], entry["day_boundary"]]
    note = entry.get("license_note")
    if note is not None:
        parts.append(note)
    return " ".join(parts)


def _variables(entry: dict[str, Any]) -> list[dict[str, str]]:
    """The columns, each with the unit it is measured in."""
    return [
        {
            "@type": "PropertyValue",
            "name": field["name"],
            "unitText": field["unit"],
            "description": field["what"],
        }
        for field in entry["fields"]
    ]


def dataset_node(
    entry: dict[str, Any],
    *,
    page_url: str,
    anchor: str,
    archive: str | None = None,
) -> dict[str, Any]:
    """One dataset, as schema.org describes a dataset.

    `@id` carries the fragment and `url` does not. They are different jobs: the
    id is what distinguishes three datasets described on one page, and the url
    is the page describing them, which is the same page for all three. A
    fragment is also the thing a `rel="canonical"` may never carry, and keeping
    it out of `url` keeps the two readings apart.

    `archive` is a DOI and it is stated of the catalogue, never of a dataset.
    An `identifier` on a `Dataset` says that the DOI identifies *that dataset*,
    and this one does not: it identifies a dated snapshot of the whole
    repository -- code, articles and every data file, the series this project
    does not license included. Said of the catalogue it is true, and a reader
    following it arrives at the archive that really holds the data.

    `sameAs` is the other direction and is per dataset, which is why the
    catalogue names a copy's address one dataset at a time: the host serves a
    page for each, and a link to the pair would not say which of the two the
    block it sits in is about.
    """
    coverage = entry["coverage"]
    ours = entry["file"] not in REPUBLISHED
    node: dict[str, Any] = {
        "@context": CONTEXT,
        "@type": "Dataset",
        "@id": f"{page_url}#{anchor}",
        "name": f"{NAME_PREFIX}{entry['title']}",
        "description": _description(entry),
        "url": page_url,
        "keywords": list(entry["keywords"]),
        "creator": dict(CREATOR if ours else SOURCE_CREATOR),
        "isAccessibleForFree": FREE,
        "variableMeasured": _variables(entry),
        "distribution": [
            {
                "@type": "DataDownload",
                "contentUrl": entry["urls"]["live"],
                "encodingFormat": ENCODING,
            },
        ],
        "includedInDataCatalog": {
            "@type": "DataCatalog",
            "name": CATALOG_NAME,
            "url": page_url,
        },
    }
    if archive is not None:
        node["includedInDataCatalog"]["identifier"] = archive

    mirrors = [mirror["url"] for mirror in entry["mirrors"]]
    if mirrors:
        node["sameAs"] = mirrors
    # A dataset with no days has no temporal extent to state. The prose says
    # "no days yet", which a reader understands; "None/None" is what the same
    # sentence becomes in a vocabulary with no word for not knowing yet.
    first, last = coverage["first_day"], coverage["last_day"]
    if first and last:
        node["temporalCoverage"] = f"{first}/{last}"

    licence = LICENSE_URLS.get(entry["license"])
    if licence is not None:
        node["license"] = licence
    return node


def _safe(payload: str) -> str:
    """JSON that cannot end the script element it is written into.

    A `<` inside a string would otherwise be read by the HTML parser before
    the JSON parser ever saw it, and `</script>` in a description would end
    the block early and spill the rest onto the page. Escaping the three
    characters costs nothing and does not change what the JSON says.
    """
    return (
        payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def block(node: dict[str, Any], *, indent: str = "") -> str:
    """One `<script type="application/ld+json">`, written out."""
    payload = json.dumps(node, ensure_ascii=False, indent=2)
    body = "\n".join(f"{indent}{line}" for line in _safe(payload).splitlines())
    return (
        f'{indent}<script type="application/ld+json">\n'
        f"{body}\n"
        f"{indent}</script>"
    )
