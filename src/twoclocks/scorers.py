"""Several experts score the same nights: who reads a stage differently from the others, and which files are odd?"""

from __future__ import annotations

import csv
import itertools
from collections.abc import Iterable
from pathlib import Path

import numpy as np

from .scores import STAGES, compare_files, consensus, kappa

# below this, we talk with the expert (docs/SCORING_GUIDE.md)
TALK = {"night": 0.50, "stage": 0.70, "stages": ("N3", "REM")}
# nights that a new expert scores before the work starts; share of trained experts who should pass
ENTRY, PASS = 5, 0.85
# rules for this test: mean kappa, lowest night, agreement in N3 and in REM
MEANS = {f"mean kappa of {m:.2f}": (m, 0.0, 0.0) for m in (0.60, 0.65, 0.70, 0.75)}
RULES = {
    **MEANS,
    "mean kappa of 0.70, and 0.60 in every night": (0.70, 0.60, 0.0),
    "mean kappa of 0.70, 0.60 in every night, and 70% in N3 and in REM": (0.70, 0.60, 0.70),
}
NIGHTS = dict[str, dict[str, np.ndarray]]  # night -> expert -> stages (0 to 4; everything else: not scored)
# what experts may write -> 0 to 4
CODES = {**{s: i for i, s in enumerate(STAGES)}, **{str(i): i for i in range(5)}, "R": 4}


def read(path: Path) -> NIGHTS:
    """A table with the columns night, scorer, epoch (from 0) and stage (0 to 4, or W, N1, N2, N3, REM)."""
    rows: dict[tuple[str, str], dict[int, int]] = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.setdefault((r["night"], r["scorer"]), {})[int(r["epoch"])] = CODES.get(r["stage"].strip(), -1)
    out: NIGHTS = {}
    for night in dict.fromkeys(n for n, _ in rows):
        long = 1 + max(e for (n, _), v in rows.items() if n == night for e in v)
        out[night] = {s: np.array([v.get(i, -1) for i in range(long)]) for (n, s), v in rows.items() if n == night}
    return out


def compare(nights: NIGHTS) -> dict:
    """Every expert against the consensus of the others and against every other, and the files that do not fit."""
    names = sorted({s for files in nights.values() for s in files})
    table = {s: np.zeros((5, 5)) for s in names}  # consensus of the others x own stage
    per_night: dict[str, dict[str, float]] = {s: {} for s in names}
    pairs: dict[tuple[str, str], list[float]] = {}
    odd, together, epochs = [], np.zeros((5, 5)), 0
    if not any(len(files) > 1 for files in nights.values()):
        raise ValueError("no night was scored by two experts yet, so there is nothing to compare")
    for night, files in nights.items():
        if len(files) < 2:
            continue
        for s, mine in files.items():
            rest = consensus(np.stack([v for k, v in files.items() if k != s]))
            ok = (mine >= 0) & (mine < 5) & (rest >= 0)
            np.add.at(table[s], (rest[ok], mine[ok]), 1)
            per_night[s][night] = kappa(mine, rest)
        for a, b in itertools.combinations(sorted(files), 2):
            pairs.setdefault((a, b), []).append(kappa(files[a], files[b]))
            ok = (files[a] >= 0) & (files[b] >= 0) & (files[a] < 5) & (files[b] < 5)
            np.add.at(together, (files[a][ok], files[b][ok]), 1)
        epochs += max(len(v) for v in files.values())
        odd += (
            [{"night": night, "expert": s, **v} for s, v in compare_files(files).items() if v["word"] != "fits"]
            if len(files) > 2
            else []
        )
    experts = {}
    for s in (s for s in names if per_night[s]):
        values, m = np.array(list(per_night[s].values())), table[s]
        agree = {k: float(m[i, i] / m[i].sum()) if m[i].sum() else None for i, k in enumerate(STAGES)}
        more = {k: float((m[:, i].sum() - m[i].sum()) / m.sum()) for i, k in enumerate(STAGES)}
        experts[s] = {
            "nights": len(values),
            "kappa": float(values.mean()),
            "lowest": float(values.min()),
            "lowest night": min(per_night[s], key=per_night[s].get),
            "below": int((values < TALK["night"]).sum()),
            "agree": agree,
            "more": more,
        }
    both = together + together.T
    share = {
        f"{STAGES[i]} or {STAGES[j]}": float(both[i, j] / max(together.sum() - np.trace(together), 1))
        for i, j in itertools.combinations(range(5), 2)
    }
    return {
        "nights": sum(len(files) > 1 for files in nights.values()),
        "epochs": epochs,
        "experts": experts,
        "pairs": {f"{a} | {b}": float(np.mean(v)) for (a, b), v in pairs.items()},
        "same": float(np.trace(together) / together.sum()),
        "disagree": dict(sorted(share.items(), key=lambda kv: -kv[1])),
        "odd": odd,
    }


def advice(name: str, e: dict) -> str:
    """One sentence for the person who trains the experts."""
    stage, more = max(e["more"].items(), key=lambda kv: abs(kv[1]))
    out = []
    if abs(more) >= 0.03:
        out.append(
            f"scores {abs(more):.0%} of the night {'more' if more > 0 else 'less'} as {stage} than the others: look at"
            f" the rule for {stage} together"
        )
    low = [k for k in TALK["stages"] if e["agree"][k] is not None and e["agree"][k] < TALK["stage"]]
    if low:
        out.append(f"agrees too rarely in {' and '.join(low)}")
    if e["below"]:
        out.append(f"{e['below']} of {e['nights']} nights below {TALK['night']:.2f}")
    return "; ".join(out) or "nothing to do"


def entry(nights: NIGHTS, guess: float = 0.2, draws: int = 2000) -> dict[str, tuple[float, float]]:
    """Is the entry test fair, and does it help?

    -> for every rule: how often these experts would pass it, and how often they would if they guessed in some of the
    epochs (``guess``). The test is a random choice of nights, the solution is the consensus of the others.
    """
    rng, passed = np.random.default_rng(1), np.zeros((len(RULES), 2))
    names = sorted({s for files in nights.values() for s in files})
    for s in names:
        cases = [
            (files[s], consensus(np.stack([v for k, v in files.items() if k != s])))
            for files in nights.values()
            if s in files and len(files) > 2
        ]
        if len(cases) < 2 * ENTRY:
            return {}  # too few nights for an answer
        picks = np.argsort(rng.random((draws, len(cases))), 1)[:, :ENTRY]
        for col, share in enumerate((0.0, guess)):
            tables = np.zeros((len(cases), 5, 5))
            for table, (mine, rest) in zip(tables, cases, strict=True):
                # a guess: the stage of any other epoch of this night
                mine = np.where(rng.random(len(mine)) < share, rng.permutation(mine), mine)
                ok = (mine >= 0) & (mine < 5) & (rest >= 0)
                np.add.at(table, (rest[ok], mine[ok]), 1)
            n = np.maximum(tables.sum((1, 2)), 1)
            chance = (tables.sum(1) * tables.sum(2)).sum(1) / n**2
            each = ((np.trace(tables, axis1=1, axis2=2) / n - chance) / np.maximum(1 - chance, 1e-9))[picks]
            pooled = tables[picks].sum(1)
            agree = np.diagonal(pooled, axis1=1, axis2=2) / np.maximum(pooled.sum(2), 1)
            for row, (mean, low, stage) in enumerate(RULES.values()):
                passed[row, col] += np.mean(
                    (each.mean(1) >= mean) & (each.min(1) >= low) & (agree[:, 3:] >= stage).all(1)
                ) / len(names)
    return {rule: (float(a), float(b)) for rule, (a, b) in zip(RULES, passed, strict=True)}


def choose(test: dict[str, tuple[float, float]]) -> str | None:
    """Our rule: the highest mean kappa that enough of the trained experts pass."""
    return next((rule for rule in reversed(MEANS) if test[rule][0] >= PASS), None)


def document(r: dict, title: str, lines: Iterable[str] = (), test: dict | None = None) -> str:
    names = list(r["experts"])
    out = [f"# Scoring report: {title}", "", "<!-- Written by `twoclocks scorers`. -->", "", *lines, ""]
    out += [
        (
            f"{r['nights']} nights with two or more experts, {r['epochs']:,} epochs, {len(names)} experts. Two experts"
            f" give the same stage in {r['same']:.0%} of the epochs."
        ),
        "",
    ]
    out += [
        "## Each expert against the consensus of the others",
        "",
        "| expert | mean kappa | lowest night | nights below "
        + f"{TALK['night']:.2f} | "
        + " | ".join(STAGES)
        + " | what to talk about |",
        "|---|---|---|---|" + "---|" * 6,
    ]
    for s, e in r["experts"].items():
        out.append(
            f"| {s} | {e['kappa']:.2f} | {e['lowest']:.2f} | {e['below']} | "
            + " | ".join("" if v is None else f"{v:.0%}" for v in e["agree"].values())
            + f" | {advice(s, e)} |"
        )
    out += ["", "The columns W to REM show how often the expert gives this stage where the others do.", ""]
    out += [
        "## Each expert against every other (mean kappa)",
        "",
        "| | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for a in names:
        out.append(
            f"| {a} | "
            + " | ".join(
                "" if a == b else f"{r['pairs'].get(f'{a} | {b}', r['pairs'].get(f'{b} | {a}', float('nan'))):.2f}"
                for b in names
            )
            + " |"
        )
    top = list(r["disagree"].items())[:4]
    out += [
        "",
        "## Where they disagree",
        "",
        "Of all epochs in which two experts give different stages: " + ", ".join(f"{k} {v:.0%}" for k, v in top) + ".",
        "",
        "## Files to look at",
        "",
    ]
    if r["odd"]:
        out += ["| night | expert | kappa with the others | what it looks like |", "|---|---|---|---|"]
        out += [
            f"| {o['night']} | {o['expert']} | {o['kappa']:.2f} | "
            + (
                f"{abs(o['late'])} epochs too {'late' if o['late'] > 0 else 'early'}: kappa would be"
                f" {o['kappa there']:.2f}"
                if o["late"]
                else "does not fit: another night, or another way of scoring"
            )
            + " |"
            for o in r["odd"]
        ]
    else:
        out += ["None."]
    if test:
        out += [
            "",
            "## Is the entry test fair?",
            "",
            (
                f"A new expert scores {ENTRY} nights before the work starts ([scoring guide](SCORING_GUIDE.md)). How"
                " often would the experts above pass, if the nights were drawn at random? And how often if they"
                " guessed in one of five epochs? The solution is the consensus of the others."
            ),
            "",
            "| rule | these experts | with guesses |",
            "|---|---|---|",
        ]
        ours = choose(test)
        out += [
            f"| **{rule}** | **{a:.0%}** | **{b:.0%}** |" if rule == ours else f"| {rule} | {a:.0%} | {b:.0%} |"
            for rule, (a, b) in test.items()
        ]
        out += [
            "",
            (
                f"Our rule for this group is a {ours}: the highest one that at least {PASS:.0%} of the experts pass."
                if ours
                else f"None of these rules lets {PASS:.0%} of the experts pass."
            )
            + " Stricter rules sound safe, but they send good experts away.",
        ]
    return "\n".join(out) + "\n"
