"""Is there a hidden force behind Bitcoin's price and chain? What is computed.

How many shared causes are needed to explain how six measures of a day move
together, who feels each, and whether the same ones are there in years kept
closed. The table in `QUESTION.md`, which was committed before this file
existed, turns that into an answer. The article's text quotes nothing that is
not in the `results.json` this writes.

Standalone on purpose: the standard library and the packages pinned in
`requirements.txt`, and no project code at all.

    python analysis.py
"""

from __future__ import annotations

import json
import platform
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy
import pandas
import scipy
import sklearn
import statsmodels
from scipy import stats
from sklearn.decomposition import FactorAnalysis
from sklearn.metrics.pairwise import cosine_similarity
from statsmodels.tsa.stattools import acf

HERE = Path(__file__).resolve().parent

# --- pins -------------------------------------------------------------------
# The commit the datasets are read at, and the last complete UTC day used. Both
# are what make an article a claim about a particular day rather than a view of
# the latest data, so they are filled in once and then left alone.

DATASET_COMMIT = "711116fafa3245283f158f8d7e9fd956a96042e5"
FIRST_DAY = "2017-08-17"
LAST_DAY = "2026-12-30"

# --- loader v2 (copied from articles/_template) ------------------------------
#
# v2 refuses the dataset's own last day. That day may still be in progress, so
# its close is provisional and its totals are low -- the published datasets say
# so themselves, the viewer will not plot it and the catalogue will not nominate
# it. An analysis had no such guard: `until` checked that the day was there, not
# that it was over, and an article pinned its final observation to a day the
# data had not finished writing. The cost that time was a seventh digit; an
# analysis run half an hour after midnight would take a thirty-minute day for a
# whole one.
# A published dataset is read at the pinned commit, over the network, so the
# analysis does not depend on the working tree it happens to sit beside. The
# checks are the ones that would otherwise be found out in the numbers rather
# than here: a missing day shifts every lag by one, and a close of zero takes a
# logarithm down with it.

REPO = "MihaiPopescu1985/BTC_pulse"
RAW = "https://raw.githubusercontent.com/{repo}/{commit}/datasets/{name}"
CACHE = HERE / ".cache"
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The published name for the day of a row, in every dataset.
DAY_FIELD = "date"


class DataProblem(Exception):
    """The data is not what the analysis was written for. Stop, do not patch."""


def pinned() -> None:
    """Refuse to run from the template's placeholders."""
    if DATASET_COMMIT == "0" * 40 or not DAY.match(LAST_DAY):
        raise DataProblem("pin DATASET_COMMIT and LAST_DAY before running this")


def fetch(name: str, commit: str) -> list[dict]:
    """One published dataset at one commit, kept in `.cache/` between runs."""
    cached = CACHE / f"{commit}-{name}"
    if cached.exists():
        return json.loads(cached.read_text("utf-8"))
    with urllib.request.urlopen(
        RAW.format(repo=REPO, commit=commit, name=name), timeout=60,
    ) as response:
        payload = response.read().decode("utf-8")
    CACHE.mkdir(exist_ok=True)
    cached.write_text(payload, "utf-8")
    return json.loads(payload)


def consecutive(rows: list[dict], day: str = DAY_FIELD) -> None:
    """Every day present, exactly once, in order."""
    days = [date.fromisoformat(row[day]) for row in rows]
    for before, after in zip(days, days[1:]):
        if after - before != timedelta(days=1):
            raise DataProblem(f"the days jump from {before} to {after}")


def positive(rows: list[dict], field: str, day: str = DAY_FIELD) -> None:
    """No price of zero or less, which a ratio or a logarithm would not survive."""
    bad = [row[day] for row in rows if not row[field] > 0]
    if bad:
        raise DataProblem(f"{len(bad)} rows have a {field} of zero or less, from {bad[0]}")


def until(rows: list[dict], last_day: str, day: str = DAY_FIELD) -> list[dict]:
    """The rows up to and including `last_day`, which must be a finished day.

    Refuses the dataset's own final row: a day the data has not moved past is
    a day that may still be in progress, and a figure resting on it is
    provisional whatever the commit says.
    """
    kept = [row for row in rows if row[day] <= last_day]
    if not kept:
        raise DataProblem(f"no rows at or before {last_day}")
    if kept[-1][day] != last_day:
        raise DataProblem(f"{last_day} is not in the data; it ends at {kept[-1][day]}")
    if rows[-1][day] == last_day:
        raise DataProblem(
            f"{last_day} is the last day in this dataset, which may still be "
            "in progress; pick a day the data has moved past"
        )
    return kept


def period(rows: list[dict], first_day: str) -> list[dict]:
    """The rows from a first day to LAST_DAY, with no day missing."""
    kept = [row for row in until(rows, LAST_DAY) if row[DAY_FIELD] >= first_day]
    if kept[0][DAY_FIELD] != first_day:
        raise DataProblem(f"{first_day} is not in the data")
    consecutive(kept)
    return kept


def table(name: str, commit: str = DATASET_COMMIT) -> list[dict]:
    """A dataset published as a header and lines, as one row per day."""
    header, *lines = fetch(name, commit)
    if header[0] != DAY_FIELD:
        raise DataProblem(f"the first column of {name} is {header[0]!r}")
    return [dict(zip(header, line, strict=True)) for line in lines]


# --- the six measures --------------------------------------------------------

MARKET = ("range", "traded")
CHAIN = ("moved", "transactions", "fee_rate", "merged")
MEASURES = MARKET + CHAIN


def measures() -> tuple[pandas.DataFrame, numpy.ndarray]:
    """The six measures of every day, and the direction of its price."""
    price = [{DAY_FIELD: row["timestamp"], **row} for row in fetch("daily_price.json", DATASET_COMMIT)]
    amounts = [{DAY_FIELD: day, "amount": amount}
               for day, amount in fetch("daily_amounts.json", DATASET_COMMIT).items()]
    price, amounts, bands, fees, coins = (period(rows, FIRST_DAY) for rows in (
        price, amounts, table("daily_tx_size.json"),
        fetch("daily_fees.json", DATASET_COMMIT), fetch("daily_coins.json", DATASET_COMMIT)))
    for rows, fields in ((price, ("open", "high", "low", "close", "volume")),
                         (amounts, ("amount",)), (fees, ("median_rate",)),
                         (coins, ("created", "spent"))):
        for field in fields:
            positive(rows, field)

    def column(rows, field):
        return numpy.array([row[field] for row in rows], dtype=float)

    transactions = [sum(value for name, value in row.items() if name != DAY_FIELD) for row in bands]
    days = [row[DAY_FIELD] for row in price]
    values = pandas.DataFrame({
        "range": numpy.log(column(price, "high") / column(price, "low")),
        "traded": numpy.log(column(price, "volume")),
        "moved": numpy.log(column(amounts, "amount")),
        "transactions": numpy.log(numpy.array(transactions, dtype=float)),
        "fee_rate": numpy.log(column(fees, "median_rate")),
        "merged": numpy.log(column(coins, "spent") / column(coins, "created")),
    }, index=days)
    return values, numpy.log(column(price, "close") / column(price, "open"))


# --- the method, as QUESTION.md sets it --------------------------------------

LAST_OLDER_DAY = "2022-12-31"
WEEKS = 13
OTHER_WEEKS = (8, 26)
MOVES = 2000            # how many times the measures are moved apart in time
AT_LEAST = 60           # days each is moved by, at the least
LUCK = 0.95
MOST = 3                # six measures cannot hold more forces than this
FEELS = 0.4
LIKE = 0.9
SEED = 20261231


def unusual(values: pandas.DataFrame, weeks: int = WEEKS) -> pandas.DataFrame:
    """Each value less the median of the same weekday in the weeks before."""
    usual = pandas.concat(
        [values.iloc[day::7].shift(1).rolling(weeks).median() for day in range(7)]
    ).sort_index()
    return (values - usual).iloc[weeks * 7:]


def on_a_bell_curve(values: pandas.DataFrame) -> numpy.ndarray:
    """The ranks of each measure, spread as a bell curve spreads them."""
    return stats.norm.ppf(stats.rankdata(values.to_numpy(), axis=0) / (len(values) + 1))


def eigenvalues(scores: numpy.ndarray) -> numpy.ndarray:
    """How much moves together, largest first."""
    return numpy.linalg.eigvalsh(numpy.corrcoef(scores.T))[::-1]


def moved_apart(scores: numpy.ndarray, random: numpy.random.Generator) -> numpy.ndarray:
    """Each measure moved in time by its own number of days, end joined to start."""
    by = random.integers(AT_LEAST, len(scores) - AT_LEAST, size=scores.shape[1])
    return numpy.column_stack([numpy.roll(one, days) for one, days in zip(scores.T, by)])


def count(scores: numpy.ndarray, random: numpy.random.Generator) -> dict:
    """How many forces there are beyond what luck gives."""
    found = eigenvalues(scores)
    luck = numpy.quantile(
        [eigenvalues(moved_apart(scores, random)) for _ in range(MOVES)], LUCK, axis=0)
    above = [bool(one > limit) for one, limit in zip(found, luck)]
    forces = above.index(False) if False in above else len(above)
    return {"forces": min(forces, MOST), "eigenvalues": found.tolist(), "luck": luck.tolist()}


def fitted(scores: numpy.ndarray, forces: int) -> FactorAnalysis:
    """The factor analysis with this many forces."""
    return FactorAnalysis(
        forces, rotation="varimax" if forces > 1 else None, svd_method="lapack", max_iter=5000,
    ).fit(scores)


def felt(one: numpy.ndarray, other: numpy.ndarray) -> list[str]:
    """The measures that feel a force in both parts of the days."""
    both = (numpy.abs(one) >= FEELS) & (numpy.abs(other) >= FEELS)
    return [name for name, yes in zip(MEASURES, both) if yes]


def compared(older: numpy.ndarray, closed: numpy.ndarray) -> list[dict]:
    """Each force of the older days, beside the most alike one of the closed days."""
    if not len(older):
        return []
    alike = numpy.abs(cosine_similarity(older, closed)) if len(closed) else None
    forces = []
    for number, one in enumerate(older):
        # The sign of a force has no meaning. It is turned so that most feel it as more.
        turn = 1.0 if one.sum() >= 0 else -1.0
        force = {"older": dict(zip(MEASURES, (one * turn).tolist())), "confirmed": False,
                 "shared": False, "felt_by": []}
        if alike is not None:
            best = int(alike[number].argmax())
            other = closed[best] * (1.0 if one @ closed[best] >= 0 else -1.0) * turn
            force["closed"] = dict(zip(MEASURES, other.tolist()))
            force["closed_number"] = best
            force["alike"] = float(alike[number, best])
            force["confirmed"] = bool(
                force["alike"] >= LIKE and alike[:, best].argmax() == number)
            if force["confirmed"]:
                force["felt_by"] = felt(one, closed[best])
                force["shared"] = bool(
                    set(force["felt_by"]) & set(MARKET) and set(force["felt_by"]) & set(CHAIN))
        forces.append(force)
    return forces


def answer(forces: list[dict]) -> dict:
    """The first line of the table that fits."""
    confirmed = [force for force in forces if force["confirmed"]]
    if not forces:
        return {"line": 1, "name": "no"}
    if not confirmed:
        return {"line": 2, "name": "undecided"}
    if any(force["shared"] for force in confirmed):
        return {"line": 3, "name": "yes, a shared one"}
    if any(len(force["felt_by"]) >= 2 for force in confirmed):
        return {"line": 4, "name": "separate forces"}
    return {"line": 5, "name": "only a weak tie"}


def judged(values: pandas.DataFrame, weeks: int = WEEKS) -> tuple[dict, dict]:
    """The whole method once. The results, and what describing the forces needs."""
    left = unusual(values, weeks)
    parts = {"older": left.loc[:LAST_OLDER_DAY], "closed": left.loc[LAST_OLDER_DAY:].iloc[1:]}
    random = numpy.random.default_rng(SEED)
    scores = {name: on_a_bell_curve(part) for name, part in parts.items()}
    counts = {name: count(one, random) for name, one in scores.items()}
    models = {name: fitted(scores[name], counts[name]["forces"]) if counts[name]["forces"] else None
              for name in parts}
    loads = {name: model.components_ if model else numpy.empty((0, len(MEASURES)))
             for name, model in models.items()}
    forces = compared(loads["older"], loads["closed"])
    confirmed = sum(force["confirmed"] for force in forces)
    results = {
        "days": {name: {"n": len(part), "first": part.index[0], "last": part.index[-1]}
                 for name, part in parts.items()},
        "counts": counts,
        "forces": forces,
        "confirmed": confirmed,
        "shared": sum(force["shared"] for force in forces),
        "how_many_is_answered": bool(
            confirmed and confirmed == counts["older"]["forces"] == counts["closed"]["forces"]),
        "answer": answer(forces),
    }
    return results, {"parts": parts, "scores": scores, "models": models}


# --- reported beside it, deciding nothing ------------------------------------

LAGS = (1, 2, 3, 7, 14, 30, 60)


def described(force: dict, number: int, worked: dict, direction: pandas.Series) -> dict:
    """How long a confirmed force lasts, its strongest days, and the price's direction."""
    told = {}
    for name, which in (("older", number), ("closed", force["closed_number"])):
        strength = worked["models"][name].transform(worked["scores"][name])[:, which]
        loads = worked["models"][name].components_[which]
        strength = strength * (1.0 if loads.sum() >= 0 else -1.0)
        days = worked["parts"][name].index
        memory = acf(strength, nlags=max(LAGS), fft=False)
        strongest = numpy.argsort(-strength, kind="stable")[:10]
        told[name] = {
            "memory": {str(lag): float(memory[lag]) for lag in LAGS},
            "strongest_days": [days[at] for at in strongest],
            "direction": float(stats.spearmanr(strength, direction.loc[days]).statistic),
        }
    return told


def after_the_review(results: dict, worked: dict, direction: pandas.Series) -> dict:
    """What a reader of the draft asked for. It decides nothing."""
    market, network = results["forces"]

    def on_the_chain(force: dict) -> float:
        one, other = ([[force[part][name] for name in CHAIN]] for part in ("older", "closed"))
        return float(abs(cosine_similarity(one, other)[0, 0]))

    told = described(network, 1, worked, direction)
    return {
        "network_force_memory": {part: told[part]["memory"] for part in told},
        "market_force_alike_on_the_chain": on_the_chain(market),
    }


def measure(values: pandas.DataFrame, direction: numpy.ndarray) -> dict:
    """Every figure of the article."""
    results, worked = judged(values)
    direction = pandas.Series(direction, index=values.index)
    for number, force in enumerate(results["forces"]):
        if force["confirmed"]:
            force["described"] = described(force, number, worked, direction)
    results["after_the_review"] = after_the_review(results, worked, direction)
    results["correlations"] = {
        name: {one: dict(zip(MEASURES, row)) for one, row in
               zip(MEASURES, numpy.corrcoef(scores.T).tolist())}
        for name, scores in worked["scores"].items()}
    results["other_weeks"] = {str(weeks): judged(values, weeks)[0] for weeks in OTHER_WEEKS}
    results["limits"] = {"feels": FEELS, "alike": LIKE, "weeks": WEEKS, "moves": MOVES}
    return results


NAMES = {"range": "Price distance", "traded": "Traded", "moved": "Bitcoin moved",
         "transactions": "Transactions", "fee_rate": "Fee rate", "merged": "Merging"}


def who_feels(numbers: dict) -> dict:
    """The two forces of the older days, beside the most alike ones of the closed days."""
    return {
        "kinds": ["up to 2022", "from 2023 on"],
        "size": FEELS,
        "groups": {
            side: [[NAMES[name], [force["older"][name], force["closed"][name]]] for name in MEASURES]
            for side, force in zip(("market", "chain"), numbers["forces"], strict=True)},
    }


# --- the results -------------------------------------------------------------

# --- writer v3 ---------------------------------------------------------------
# `results.json` is the article's evidence and the only thing its text may
# quote. It is committed, so it has to be byte-identical from one run to the
# next: sorted keys, a fixed indent, no timestamp of the run and nothing random.
# `meta` is what makes the numbers checkable years from now -- which data, which
# days, how many, and which versions computed them.
#
# v2 refuses to write an infinity or a NaN. Python spells them `Infinity` and
# `NaN`, which no JSON parser outside Python will read, so the article's own
# page would be the thing that discovered it.
#
# v3 writes `meta.license`, and makes the caller say whether any figure came
# from the price. Our own data is CC0, but the price series is Binance's and we
# grant nothing on it, so results computed from it cannot be dedicated to the
# public domain by us. The caller has to answer because only it knows which
# datasets it read, and a wrong default here would be a licence claim nobody
# checked. `price_derived` has no default for that reason.


ANALYSIS_LICENSE = "Analysis CC0."
PRICE_DERIVED_LICENSE = (
    "Analysis CC0; contains values derived from Binance price data, which "
    "BTC_pulse does not license."
)


def write(
    out: Path,
    *,
    rows: list[dict],
    numbers: dict,
    charts: dict,
    libraries: dict,
    price_derived: bool,
) -> dict:
    """The results, written where they can be committed, and returned.

    `price_derived` says whether any figure here was computed from
    `daily_price.json`. Pass it honestly: it decides what the file claims
    about its own terms.
    """
    results = {
        "meta": {
            "dataset_commit": DATASET_COMMIT,
            "first_day": rows[0][DAY_FIELD],
            "last_day": rows[-1][DAY_FIELD],
            "license": PRICE_DERIVED_LICENSE if price_derived else ANALYSIS_LICENSE,
            "n": len(rows),
            "python": platform.python_version(),
            "libraries": libraries,
        },
        "numbers": numbers,
        "charts": charts,
    }
    out.write_text(
        json.dumps(
            results, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False,
        ) + "\n",
        "utf-8",
    )
    return results


def main(out: Path | None = None) -> int:
    """Compute everything the article claims, and write it down."""
    pinned()
    values, direction = measures()
    numbers = measure(values, direction)
    results = write(
        out or HERE / "results.json",
        rows=[{DAY_FIELD: day} for day in values.index],
        numbers=numbers,
        charts={"felt": who_feels(numbers)},
        libraries={
            "numpy": numpy.__version__,
            "pandas": pandas.__version__,
            "scikit-learn": sklearn.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        price_derived=True,
    )

    meta = results["meta"]
    print(f"{meta['n']} days, {meta['first_day']} to {meta['last_day']}")
    return 0


if __name__ == "__main__":
    # A stopped analysis is a message, not a traceback. The test keeps the
    # exception, where the traceback is the useful half.
    try:
        status = main()
    except DataProblem as problem:
        raise SystemExit(f"analysis.py: {problem}") from None
    raise SystemExit(status)
