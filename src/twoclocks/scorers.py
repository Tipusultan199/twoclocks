"""Several experts score the same nights: who agrees with the others, who reads a stage differently, and which files are odd?"""

from __future__ import annotations

import csv
import itertools
from collections.abc import Iterable
from pathlib import Path

import numpy as np

from .scores import STAGES, compare_files, consensus, kappa

ACCEPT = {"mean": 0.70, "lowest": 0.60, "stages": 0.70, "which": ("N3", "REM")}  # the rules of docs/SCORING_GUIDE.md
NIGHTS = dict[str, dict[str, np.ndarray]]  # night -> expert -> stages (0 to 4; everything else: not scored)
CODES = {**{s: i for i, s in enumerate(STAGES)}, **{str(i): i for i in range(5)}, "R": 4}  # what experts may write -> 0 to 4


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
    """Every expert against the consensus of the others, every expert against every other, and the files that do not fit."""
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
        odd += [{"night": night, "expert": s, **v} for s, v in compare_files(files).items() if v["word"] != "fits"] if len(files) > 2 else []
    experts = {}
    for s in (s for s in names if per_night[s]):
        values, m = np.array(list(per_night[s].values())), table[s]
        agree = {k: float(m[i, i] / m[i].sum()) if m[i].sum() else None for i, k in enumerate(STAGES)}
        more = {k: float((m[:, i].sum() - m[i].sum()) / m.sum()) for i, k in enumerate(STAGES)}
        accepted = {"mean kappa": bool(values.mean() >= ACCEPT["mean"]), "lowest night": bool(values.min() >= ACCEPT["lowest"]), **{k: agree[k] is None or agree[k] >= ACCEPT["stages"] for k in ACCEPT["which"]}}
        experts[s] = {"nights": len(values), "kappa": float(values.mean()), "lowest": float(values.min()), "lowest night": min(per_night[s], key=per_night[s].get), "below": int((values < ACCEPT["lowest"]).sum()), "agree": agree, "more": more, "accepted": accepted}
    both = together + together.T
    share = {f"{STAGES[i]} or {STAGES[j]}": float(both[i, j] / max(together.sum() - np.trace(together), 1)) for i, j in itertools.combinations(range(5), 2)}
    return {"nights": sum(len(files) > 1 for files in nights.values()), "epochs": epochs, "experts": experts, "pairs": {f"{a} | {b}": float(np.mean(v)) for (a, b), v in pairs.items()}, "same": float(np.trace(together) / together.sum()), "disagree": dict(sorted(share.items(), key=lambda kv: -kv[1])), "odd": odd}


def advice(name: str, e: dict) -> str:
    """One sentence for the person who trains the experts."""
    stage, more = max(e["more"].items(), key=lambda kv: abs(kv[1]))
    out = []
    if abs(more) >= 0.03:
        out.append(f"scores {abs(more):.0%} of the night {'more' if more > 0 else 'less'} as {stage} than the others: look at the rule for {stage} together")
    low = [k for k in ACCEPT["which"] if not e["accepted"][k]]
    if low:
        out.append(f"agrees too rarely in {' and '.join(low)}")
    if e["below"]:
        out.append(f"{e['below']} of {e['nights']} nights below {ACCEPT['lowest']:.2f}")
    return "; ".join(out) or "nothing to do"


def document(r: dict, title: str, lines: Iterable[str] = ()) -> str:
    names = list(r["experts"])
    out = [f"# Scoring report: {title}", "", "<!-- Written by `twoclocks scorers`. -->", "", *lines, ""]
    out += [f"{r['nights']} nights with two or more experts, {r['epochs']:,} epochs, {len(names)} experts. Two experts give the same stage in {r['same']:.0%} of the epochs.", ""]
    out += ["## Each expert against the consensus of the others", "", "| expert | mean kappa | lowest night | nights below " + f"{ACCEPT['lowest']:.2f} | " + " | ".join(STAGES) + " | what to talk about |", "|---|---|---|---|" + "---|" * 6]
    for s, e in r["experts"].items():
        out.append(f"| {s} | {e['kappa']:.2f} | {e['lowest']:.2f} | {e['below']} | " + " | ".join("" if v is None else f"{v:.0%}" for v in e["agree"].values()) + f" | {advice(s, e)} |")
    out += ["", f"Accepted experts reach a mean kappa of {ACCEPT['mean']:.2f}, {ACCEPT['lowest']:.2f} in every night, and {ACCEPT['stages']:.0%} in N3 and REM ([scoring guide](SCORING_GUIDE.md)). The columns W to REM show how often the expert gives this stage where the others do.", ""]
    out += ["## Each expert against every other (mean kappa)", "", "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for a in names:
        out.append(f"| {a} | " + " | ".join("" if a == b else f"{r['pairs'].get(f'{a} | {b}', r['pairs'].get(f'{b} | {a}', float('nan'))):.2f}" for b in names) + " |")
    top = list(r["disagree"].items())[:4]
    out += ["", "## Where they disagree", "", "Of all epochs in which two experts give different stages: " + ", ".join(f"{k} {v:.0%}" for k, v in top) + ".", "", "## Files to look at", ""]
    if r["odd"]:
        out += ["| night | expert | kappa with the others | what it looks like |", "|---|---|---|---|"]
        out += [f"| {o['night']} | {o['expert']} | {o['kappa']:.2f} | " + (f"{abs(o['late'])} epochs too {'late' if o['late'] > 0 else 'early'}: kappa would be {o['kappa there']:.2f}" if o["late"] else "does not fit: another night, or another way of scoring") + " |" for o in r["odd"]]
    else:
        out += ["None."]
    return "\n".join(out) + "\n"
