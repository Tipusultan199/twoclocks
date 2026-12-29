"""A validation report: does a device's sleep staging agree with human experts?

Criteria come first, then numbers, then the verdict.
"""

from __future__ import annotations

import numpy as np
from scipy import stats

from .scores import STAGES

DEVICE, HUMAN = "computer on headband", "human"
# fixed in docs/ANALYSIS_PLAN.md, for the lower end of the 95 % interval
CRITERIA = {"kappa": 0.60, "stages": 0.70, "which": ("W", "N2", "N3", "REM")}


def digits(text: str) -> np.ndarray:
    return np.array([int(c) if c in "01234" else -1 for c in text])


def table(human: np.ndarray, device: np.ndarray) -> np.ndarray:
    """How often each stage of the experts (rows) meets each stage of the device (columns)."""
    m, ok = np.zeros((5, 5)), (human >= 0) & (device >= 0)
    np.add.at(m, (human[ok], device[ok]), 1)
    return m


def rates(m: np.ndarray) -> np.ndarray:
    """From one or many tables (human x device): kappa, agreement, and positive and negative agreement of each stage."""
    n = m.sum((-1, -2))
    hit = np.trace(m, axis1=-2, axis2=-1)
    human, device = m.sum(-1), m.sum(-2)
    chance = (human * device).sum(-1) / n**2
    diagonal = np.diagonal(m, axis1=-2, axis2=-1)
    positive = diagonal / np.maximum(human, 1)
    negative = (n[..., None] - human - device + diagonal) / np.maximum(n[..., None] - human, 1)
    return np.concatenate([np.stack([(hit / n - chance) / (1 - chance), hit / n], -1), positive, negative], -1)


def night_measures(stages: np.ndarray) -> list[float]:
    """Measures of a whole night.

    Minutes asleep, efficiency (%), minutes until asleep, minutes awake after that, minutes until REM, and minutes in
    N1, N2, N3 and REM.
    """
    asleep = np.flatnonzero(stages > 0)
    if len(asleep) == 0:
        return [0.0, 0.0, len(stages) / 2, 0.0, float("nan"), 0.0, 0.0, 0.0, 0.0]
    first, scored = asleep[0], max(np.sum(stages >= 0), 1)
    rem = np.flatnonzero(stages == 4)
    return [
        len(asleep) / 2,
        100 * len(asleep) / scored,
        first / 2,
        np.sum(stages[first:] == 0) / 2,
        (rem[0] - first) / 2 if len(rem) else float("nan"),
        *(np.sum(stages == k) / 2 for k in (1, 2, 3, 4)),
    ]


def planning(each: np.ndarray, sizes=(10, 20, 30, 40, 60, 80, 120), studies: int = 1000) -> dict[int, dict[str, float]]:
    """How often would a study with so many people meet each criterion, if its people were like these?

    ``each`` holds one table per person. Every imagined study draws its people from the real ones. Its interval comes
    from leaving out one person after the other.
    """
    names = ["kappa", *CRITERIA["which"]]
    place = [0, *(2 + STAGES.index(s) for s in CRITERIA["which"])]
    limit = np.array([CRITERIA["kappa"], *[CRITERIA["stages"]] * len(CRITERIA["which"])])
    rng, out = np.random.default_rng(2), {}
    for n in sizes:
        people = each[rng.integers(len(each), size=(studies, n))]
        total = people.sum(1)
        without = rates(total[:, None] - people)[..., place]
        error = np.sqrt((n - 1) / n * ((without - without.mean(1, keepdims=True)) ** 2).sum(1))
        met = rates(total)[..., place] - stats.t.ppf(0.975, n - 1) * error >= limit
        out[n] = {**dict(zip(names, met.mean(0).tolist(), strict=True)), "all": float(met.all(1).mean())}
    return out


MEASURES = (
    "total sleep time (min)",
    "sleep efficiency (%)",
    "time until asleep (min)",
    "awake after falling asleep (min)",
    "time until REM (min)",
    "N1 (min)",
    "N2 (min)",
    "N3 (min)",
    "REM (min)",
)


def summary(nights: list[dict]) -> dict:
    rows = []
    for n in nights:
        h, d = (digits(n["stages"][k]) for k in (HUMAN, DEVICE))
        long = min(len(h), len(d))
        both = (h[:long] >= 0) & (d[:long] >= 0)
        if both.any():
            rows.append((
                n["night"],
                (n["person"] or {}).get("pid", n["night"]),
                np.where(both, h[:long], -1),
                np.where(both, d[:long], -1),
            ))
    people = sorted({p for _, p, _, _ in rows})
    each = np.stack([sum(table(h, d) for _, q, h, d in rows if q == p) for p in people])
    pick = np.random.default_rng(1).integers(len(people), size=(10_000, len(people)))
    value, some = rates(each.sum(0)), rates(each[pick].sum(1))
    low, high = np.nanquantile(some, [0.025, 0.975], axis=0)
    names = ["kappa", "agreement", *(f"{s} positive" for s in STAGES), *(f"{s} negative" for s in STAGES)]
    out = {
        "nights": len(rows),
        "people": len(people),
        "epochs": int(each.sum()),
        "table": each.sum(0).tolist(),
        "rates": {k: [float(value[i]), float(low[i]), float(high[i])] for i, k in enumerate(names)},
        "measures": {},
    }
    a, b = (np.array([night_measures(row[k]) for row in rows]) for k in (2, 3))
    for i, k in enumerate(MEASURES):
        ok = np.isfinite(a[:, i]) & np.isfinite(b[:, i])
        gap = (b - a)[ok, i]
        out["measures"][k] = {
            "nights": int(ok.sum()),
            "human": float(a[ok, i].mean()),
            "device": float(b[ok, i].mean()),
            "difference": float(gap.mean()),
            "limits": (
                [float(gap.mean() - 1.96 * gap.std(ddof=1)), float(gap.mean() + 1.96 * gap.std(ddof=1))]
                if len(gap) > 1
                else None
            ),
        }
    met = {
        "kappa": bool(low[0] >= CRITERIA["kappa"]),
        **{s: bool(low[2 + STAGES.index(s)] >= CRITERIA["stages"]) for s in CRITERIA["which"]},
    }
    return out | {"met": met, "planning": {str(n): v for n, v in planning(each).items()}}


def document(v: dict) -> str:
    r = v["rates"]
    yes = "**met**" if all(v["met"].values()) else "**not met**"
    out = ["# Device validation report (example)", "", "<!-- Written by `twoclocks report`. -->", ""]
    out += [
        (
            "This is an exercise with public data: the report that a validation study ends with. It is not a statement"
            " about any product."
        ),
        (
            'The "device" is the EEG headband of the BOAS data together with the staging model of the authors. They'
            " trained the model on human scores with cross-validation and published its stages (`stage_ai`)."
        ),
        "",
    ]
    out += [
        "## Question",
        "",
        (
            "Do the sleep stages from the headband agree with the consensus of human experts who scored the sleep lab's"
            " recording of the same night?"
        ),
        "",
    ]
    out += [
        "## Data",
        "",
        (
            f"{v['nights']} nights of {v['people']} people, {v['epochs']:,} epochs of 30 seconds in which both have a"
            " stage. None of these nights was used to choose anything. The two recordings of a night were compared"
            " epoch by epoch; clock errors in these files are far below one epoch, so they do not matter here."
        ),
        "",
    ]
    out += [
        "## Criteria, fixed before the data were opened",
        "",
        f"1. The lower end of the 95 % interval of Cohen's kappa is at least {CRITERIA['kappa']:.2f}.",
        (
            "2. For W, N2, N3 and REM, the lower end of the 95 % interval of the positive percent agreement (PPA) is"
            f" at least {CRITERIA['stages']:.0%}."
        ),
        "",
        "N1 has no criterion, because human experts do not agree on it either.",
        "",
    ]
    out += [
        f"## Result: {yes}",
        "",
        "| | value | 95 % interval | criterion | |",
        "|---|---|---|---|---|",
        (
            f"| kappa | {r['kappa'][0]:.2f} | {r['kappa'][1]:.2f} to {r['kappa'][2]:.2f} | at least"
            f" {CRITERIA['kappa']:.2f} | {'met' if v['met']['kappa'] else 'not met'} |"
        ),
        f"| same stage | {r['agreement'][0]:.1%} | {r['agreement'][1]:.1%} to {r['agreement'][2]:.1%} | | |",
    ]
    for s in STAGES:
        a = r[f"{s} positive"]
        out.append(
            f"| {s}, PPA | {a[0]:.1%} | {a[1]:.1%} to {a[2]:.1%} | "
            + (
                f"at least {CRITERIA['stages']:.0%} | {'met' if v['met'][s] else 'not met'} |"
                if s in v["met"]
                else "| |"
            )
        )
    for s in STAGES:
        a = r[f"{s} negative"]
        out.append(f"| {s}, NPA | {a[0]:.1%} | {a[1]:.1%} to {a[2]:.1%} | | |")
    out += [
        "",
        (
            "Intervals come from 10,000 random draws of people. PPA (positive percent agreement): of the epochs to"
            " which the experts gave this stage, the share to which the device gave it, too. NPA: of all other epochs,"
            " the share to which the device did not give it."
        ),
        "",
    ]
    out += [
        "## Which stages are confused",
        "",
        "| experts \\ device | " + " | ".join(STAGES) + " |",
        "|---|" + "---|" * 5,
    ]
    out += [
        f"| {STAGES[i]} | " + " | ".join(f"{100 * x / max(sum(row), 1):.0f} %" for x in row) + " |"
        for i, row in enumerate(v["table"])
    ]
    out += [
        "",
        "## Measures of the whole night",
        "",
        "| | experts | device | mean difference | 95 % of the nights lie between |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {k} | {m['human']:.0f} | {m['device']:.0f} | {m['difference']:+.1f} | "
        + (f"{m['limits'][0]:+.0f} and {m['limits'][1]:+.0f} |" if m["limits"] else "|")
        for k, m in v["measures"].items()
    ]
    names, plan = list(v["met"]), v["planning"]
    hopeless = [
        k
        for k in names
        if (r["kappa"][0] < CRITERIA["kappa"] if k == "kappa" else r[f"{k} positive"][0] < CRITERIA["stages"])
    ]
    enough = next((n for n, p in plan.items() if all(p[k] >= 0.9 for k in names if k not in hopeless)), None)
    out += [
        "",
        "## How many people would the next study need?",
        "",
        (
            "This part was added after the plan and has no criterion. If the people of the next study were like these,"
            " a study would meet each criterion with this chance:"
        ),
        "",
    ]
    out += [
        "| people | " + " | ".join(k if k == "kappa" else f"{k}, PPA" for k in names) + " | all together |",
        "|---|" + "---|" * (len(names) + 1),
    ]
    out += [f"| {n} | " + " | ".join(f"{p[k]:.0%}" for k in names) + f" | {p['all']:.0%} |" for n, p in plan.items()]
    out += [
        "",
        (
            f"About {enough} people give a chance of 90 % for each criterion"
            if enough
            else "Even the largest study in this table has less than a 90 % chance for one of the criteria"
        )
        + (
            f" except {' and '.join(hopeless)}. There, more people do not help: the value itself is below the limit, so"
            " the device has to get better first."
            if hopeless
            else "."
        ),
    ]
    out += [
        "",
        "## Limits",
        "",
        (
            "- One headband, one group of researchers, people without severe illness. A study for a medical claim needs"
            " the people for whom the device is meant."
        ),
        (
            "- The experts' consensus is the reference, but experts disagree, too. In the Dreem data of this repository"
            " two experts agree with a kappa of about 0.7."
        ),
        (
            "- The analysis software would have to be validated itself (IEC 62304, ISO 13485);"
            " [REQUIREMENTS.md](REQUIREMENTS.md) shows how each requirement is linked to its tests."
        ),
        "",
    ]
    return "\n".join(out)
