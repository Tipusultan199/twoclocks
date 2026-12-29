"""Tables and figures from a finished study. Every number in README.md and docs/RESULTS.md comes from here."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import quality, validate

METHODS = ("as published", "one shift", "one line", "TwoClocks")
PLAIN = {
    "as published": "files as published",
    "one shift": "best single shift",
    "one line": "one straight line (Luna)",
    "TwoClocks": "TwoClocks",
}
MARKS = ("<!-- results: written by `twoclocks report` -->", "<!-- end of results -->")
# ms: the pulse cannot show longer jumps (see pulse.REACH); beyond that, the next heart beat was taken for the same one
LONGEST = 500
OWN_PLACE = ("F9",)  # findings of this check name a time, so new ones can be told from old ones


def load(run: Path) -> tuple[list[dict], list[dict], dict]:
    """Answers of all nights, of all people with four devices, and of the scoring study."""
    nights = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(run.glob("sub-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    ]
    people = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run.glob("x*.json"))]
    path = run / "dreem.json"
    return nights, people, json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def interval(values, people, stat: Callable = np.mean, draws: int = 10_000) -> tuple[float, float]:
    """95 % confidence interval from random draws of people; all nights of a person stay together."""
    values, (_, who) = np.asarray(values, float), np.unique(np.asarray(people), return_inverse=True)
    rng, n = np.random.default_rng(1), who.max() + 1
    if stat is np.mean:
        total, count = np.bincount(who, values, n), np.bincount(who, minlength=n)
        pick = rng.integers(n, size=(draws, n))
        out = total[pick].sum(1) / count[pick].sum(1)
    else:
        groups = [values[who == k] for k in range(n)]
        out = [stat(np.concatenate([groups[k] for k in rng.integers(n, size=n)])) for _ in range(draws // 5)]
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def pid(night: dict) -> str:
    return (night["person"] or {}).get("pid", night["night"])


# ------------------------------------------------------------------ one function per question


def q1(nights: list[dict]) -> dict:
    rows = [n for n in nights if n.get("q1")]
    jump = np.array([len(n["map"]["jumps"]) > 0 for n in rows])
    per = {
        m: {
            k: np.array([np.mean([side[m][k] for side in n["q1"].values() if m in side] or [np.nan]) for n in rows])
            for k in ("median", "q95", "over10", "over20")
        }
        for m in METHODS
    }
    who = [pid(n) for n in rows]
    out = {"nights": len(nights), "aligned": len(rows), "with jumps": int(jump.sum()), "table": {}}
    for m in METHODS:
        v = per[m]
        ok = np.nan_to_num(v["q95"], nan=np.inf) <= 10
        out["table"][m] = {
            "median": float(np.nanmedian(v["median"])),
            "q95": float(np.nanmedian(v["q95"])),
            "worst": float(np.nanmax(v["q95"])),
            "within10": int(ok.sum()),
            "within10 ci": interval(ok, who),
            "over20": float(np.nanmean(v["over20"])),
            "refused": int(np.isnan(v["q95"]).sum()),
            "q95 without jumps": float(np.nanmedian(v["q95"][~jump])),
            "q95 with jumps": float(np.nanmedian(v["q95"][jump])) if jump.any() else None,
            "worst without jumps": float(np.nanmax(v["q95"][~jump])),
            "within10 without jumps": int(ok[~jump].sum()),
            "within10 with jumps": int(ok[jump].sum()),
        }
    out["better than line"] = {
        "median difference": float(np.nanmedian(per["one line"]["q95"] - per["TwoClocks"]["q95"])),
        "ci": interval(np.nan_to_num(per["one line"]["q95"] - per["TwoClocks"]["q95"]), who, np.median),
    }
    out["jumps"] = []
    for n in rows:
        for j in n["map"]["jumps"]:
            other = [
                next((k["size"] * 1000 for k in s["jumps"] if abs(k["at"] - j["at"]) < 120), None) for s in n["sides"]
            ]
            out["jumps"].append({
                "night": n["night"],
                "hour": j["at"] / 3600,
                "ms": j["size"] * 1000,
                "silent": j["silent"],
                "who": j["who"],
                "left": other[0],
                "right": other[1],
            })
    # one side of the head has no usable signal, so nothing is left for the test
    out["untested"] = [n["night"] for n, v in zip(rows, per["TwoClocks"]["q95"], strict=True) if np.isnan(v)]
    out["per night"] = {
        "night": [n["night"] for n in rows],
        "jump": jump.tolist(),
        **{m: per[m]["q95"].tolist() for m in METHODS},
    }
    out["largest"] = [float(max(abs(p["shift"]) for p in n["map"]["pieces"]) * 1000) for n in rows]
    return out


def q2(nights: list[dict]) -> dict:
    rows = [n for n in nights if n.get("q2")]
    found = [j for n in rows for j in n["q2"].get("TwoClocks", {}).get("jumps", [])]
    seen = [j for j in found if j["visible"]]
    hits = [j for j in seen if j["found"]]
    false = sum(len(n["q2"].get("TwoClocks", {}).get("false", [])) for n in rows)
    out = {
        "nights": len(rows),
        "breaks": len(found),
        "visible": len(seen),
        "found": len(hits),
        "found without trace": [
            sum(j["found"] for j in seen if not j["silent"]),
            sum(1 for j in seen if not j["silent"]),
        ],
        "invisible found": sum(j["found"] for j in found if not j["visible"]),
        "false": false,
        "late": float(np.median([abs(j["late"]) for j in hits])) if hits else None,
        "wrong ms": float(np.median([abs(j["wrong"]) for j in hits]) * 1000) if hits else None,
        "smallest": min((abs(j["size"]) for j in seen), default=None),
        "missed": [j for j in seen if not j["found"]],
        "table": {},
    }
    for m in METHODS[1:]:
        e = np.array([n["q2"].get(m, {}).get("q95", np.inf) for n in rows])
        out["table"][m] = {
            "within10": int((e <= 10).sum()),
            "median q95": float(np.median(e)) if np.isfinite(np.median(e)) else None,
            "refused": sum(bool(n["q2"].get(m, {}).get("refused")) for n in rows),
        }
    return out


def q3(nights: list[dict]) -> dict:
    pairs = [p for n in nights for p in n["q3"]]
    wrong = sum(p["accepted"] for p in pairs)
    return {
        "pairs": len(pairs),
        "same person": sum(p["same person"] for p in pairs),
        "accepted": wrong,
        "upper": 1 - 0.05 ** (1 / len(pairs)) if pairs and not wrong else None,
        "own refused": [n["night"] for n in nights if "map" not in n],
    }


def q4(people: list[dict]) -> dict:
    pairs = [{"person": p["person"], "device": d, **v} for p in people for d, v in p["pairs"].items()]
    good = [v for v in pairs if v["same"] and v["expert"]]
    loops = [v["q95"] for p in people for v in p["loops"].values()]
    return {
        "pairs": pairs,
        "aligned": sum(v["same"] for v in pairs),
        "compared": len(good),
        "largest q95": max((v["against expert"]["q95"] for v in good), default=None),
        "median q95": float(np.median([v["against expert"]["q95"] for v in good])) if good else None,
        "largest constant": max((abs(v["against expert"]["constant"]) for v in good), default=None),
        "wrong rates": sorted(
            {p["person"] for p in people if any(abs(v.get("ratio", 1) - 1) > 1e-6 for v in p["pairs"].values())}
        ),
        "loops": len(loops),
        "loops q95 median": float(np.median(loops)) if loops else None,
        "loops q95 largest": max(loops, default=None),
        "seconds": float(np.mean([p["seconds"] for p in people])) if people else None,
        "drift": [min(d for v in good for d in v["drift"]), max(d for v in good for d in v["drift"])] if good else None,
    }


def q5(nights: list[dict]) -> dict:
    faults: dict = {}
    rows = [n for n in nights if n["q5"]["faults"]]
    for name in rows[0]["q5"]["faults"]:
        cases = [(n, n["q5"]["faults"][name]) for n in rows]
        check = cases[0][1]["check"]
        cases = [
            (n, c) for n, c in cases if check in OWN_PLACE or all(f["check"] != check for f in n["q5"]["untouched"])
        ]
        missed = [n["night"] for n, c in cases if not c["found"]]
        faults[name] = {
            "check": check,
            "cases": len(cases),
            "found": len(cases) - len(missed),
            "missed": missed,
            "also": sorted({a for _, c in cases for a in c["also"]}),
            "message": next((c["message"] for _, c in cases if c["message"]), ""),
        }
    messages = [
        {"night": n["night"], **{k: f[k] for k in ("check", "level", "where", "what")}}
        for n in nights
        for f in n["q5"]["untouched"]
    ]
    count = {c: sum(m["check"] == c for m in messages) for c in sorted({m["check"] for m in messages})}
    return {
        "faults": faults,
        "messages": messages,
        "count": count,
        "nights with messages": len({m["night"] for m in messages}),
        "to check": [m for m in messages if m["check"] not in ("F7", "F9", "Q1", "S3", "S4")],
    }


def q6(nights: list[dict]) -> dict:
    rows = [(pid(n), np.array(n["q6"]["counts"])) for n in nights if n.get("q6")]
    people = sorted({p for p, _ in rows})
    sums = np.stack([sum(c for q, c in rows if q == p) for p in people])  # person x group x word
    total = sums.sum(0)
    pick = np.random.default_rng(1).integers(len(people), size=(10_000, len(people)))
    some = sums[pick].sum(1)

    def share(t, group):
        return 1 - t[..., group, 0] / np.maximum(t[..., group, :].sum(-1), 1)

    loud = total[2].copy()
    loud[1] = 0
    return {
        "good epochs": int(total[0].sum()),
        "bad epochs": int(total[2].sum()),
        "called bad of good": float(share(total, 0)),
        "called bad of good ci": np.quantile(share(some, 0), [0.025, 0.975]).tolist(),
        "found of bad": float(share(total, 2)),
        "found of bad ci": np.quantile(share(some, 2), [0.025, 0.975]).tolist(),
        "found of bad, not silent": float(1 - loud[0] / max(loud.sum(), 1)),
        "reasons": dict(zip(quality.WORDS, total[2].tolist(), strict=True)),
    }


def q7(nights: list[dict], run: Path) -> dict:
    parts = {n["night"]: np.load(run / f"{n['night']}.npz") for n in nights if n.get("q7")}
    # at least 20 good epochs on both sides
    rows = [n for n in nights if n.get("q7") and parts[n["night"]]["yy_repaired"].min() > 20 * 30 * 64]
    who = [pid(n) for n in rows]
    out: dict = {"nights": len(rows), "similarity": {}}
    for band in ("spindle band", "slow waves", "0.5 to 30 Hz"):
        v = {
            k: np.array(
                [n["q7"][k][band]["median"] if n["q7"][k][band]["median"] is not None else np.nan for n in rows]
            )
            for k in ("as published", "repaired")
        }
        h = {
            k: np.array(
                [n["q7"][k][band]["over half"] if n["q7"][k][band]["over half"] is not None else np.nan for n in rows]
            )
            for k in v
        }
        ok = np.isfinite(v["repaired"]) & np.isfinite(v["as published"])
        out["similarity"][band] = {
            **{k: float(np.median(x[ok])) for k, x in v.items()},
            **{f"{k} over half": float(np.mean(x[ok])) for k, x in h.items()},
            "gain ci": interval((v["repaired"] - v["as published"])[ok], np.array(who)[ok], np.median),
            "nights": {k: x.tolist() for k, x in v.items()},
        }
    parts = {n["night"]: dict(parts[n["night"]]) for n in rows}
    sums = {t: {k: sum(z[f"{k}_{t}"] for z in parts.values()) for k in ("xx", "xy")} for t in ("published", "repaired")}
    model: dict = {"published": [], "repaired": []}
    for p in dict.fromkeys(who):
        own = [n["night"] for n in rows if pid(n) == p]
        for t in model:
            xx, xy = (sums[t][k] - sum(parts[o][f"{k}_{t}"] for o in own) for k in ("xx", "xy"))
            w = np.linalg.solve(xx + 1e-3 * np.trace(xx) / len(xx) * np.eye(len(xx)), xy)
            for o in own:
                z = parts[o]
                left = z["yy_repaired"] - 2 * (w * z["xy_repaired"]).sum(0) + (w * (z["xx_repaired"] @ w)).sum(0)
                model[t].append((o, p, float(np.mean(1 - left / np.maximum(z["yy_repaired"], 1e-9)))))
    a, b = (np.array([v[2] for v in model[t]]) for t in ("published", "repaired"))
    out["model"] = {
        "published": float(np.median(a)),
        "repaired": float(np.median(b)),
        "gain": float(np.median(b - a)),
        "gain ci": interval(b - a, [v[1] for v in model["published"]], np.median),
        "better": int((b > a).sum()),
    }
    return out


def q8(d: dict) -> dict:
    keys = list(d["budget"])
    kappa = {k: np.array([v[0] for v in d["budget"][k]]) for k in keys}
    nights = np.arange(d["nights"])
    out: dict = {
        "nights": d["nights"],
        "table": {
            k: {
                "kappa": float(kappa[k].mean()),
                "ci": interval(kappa[k], nights),
                "cost": float(np.mean([v[1] for v in d["budget"][k]])),
            }
            for k in keys
        },
        "pair kappa": float(np.mean(d["pair kappa"])),
    }
    main = "one expert, second look where the computer disagrees"
    for name, other in (
        ("against two and a third", "two experts, a third decides"),
        ("against random places", "one expert, second look at random epochs"),
        ("against three", "three experts"),
        ("against one", "one expert"),
    ):
        gap = kappa[main] - kappa[other]
        out[name] = {"difference": float(gap.mean()), "ci": interval(gap, nights)}
    return out


def q9(d: dict) -> dict:
    moved = [v for v in d["faults"]["moved"] if v["was"] == "fits"]
    alien = [v for v in d["faults"]["other night"] if v["was"] == "fits"]
    return {
        "odd": d["odd files"],
        "files": 5 * d["nights"],
        "moved": [sum(v["found"] == v["late"] for v in moved), len(moved)],
        "moved noticed": sum(v["word"] != "fits" for v in moved),
        "other night": [sum(v["word"] != "fits" for v in alien), len(alien)],
    }


def pulse(rows: list[dict]) -> dict:
    """Clock jumps as the EEG and as the pulse show them, and how much the pulse changes where no clock jumped."""
    found = [
        {"night": r["night"], "hour": j["at"] / 3600, "eeg": j["eeg"], "pulse": j["pulse"]["ms"]}
        for r in rows
        for j in r.get("jumps", [])
        if j["pulse"]
    ]
    jumps, slipped = ([j for j in found if (abs(j["pulse"]) > LONGEST) == far] for far in (False, True))
    quiet = [r["quiet"]["ms"] for r in rows if r.get("quiet")]
    a, b = (np.array([j[k] for j in jumps]) for k in ("eeg", "pulse"))
    return {
        "nights": sum(r["pulse"] for r in rows),
        "jumps": jumps,
        "slipped": slipped,
        "same direction": int((a * b > 0).sum()),
        "difference": float(np.median(np.abs(a - b))) if jumps else None,
        "mean eeg": float(a.mean()) if jumps else None,
        "mean pulse": float(b.mean()) if jumps else None,
        "quiet": quiet,
        "quiet size": float(np.median(np.abs(quiet))) if quiet else None,
    }


def numbers(run: Path) -> dict:
    nights, people, dreem = load(run)
    if not nights:
        raise SystemExit(
            f"There are no nights in {run}. Please run `twoclocks study` first, or name the folder that holds its"
            " answers, for example --run runs/main/test."
        )
    out = {
        "q1": q1(nights),
        "q2": q2(nights),
        "q3": q3(nights),
        "q5": q5(nights),
        "q6": q6(nights),
        "q7": q7(nights, run),
        "q10": validate.summary(nights),
        "about": json.loads((run / "about.json").read_text(encoding="utf-8")) if (run / "about.json").exists() else {},
        "hours": float(sum(n["hours"] for n in nights)),
        "seconds per night": float(np.mean([n["seconds"] for n in nights])),
    }
    if people:
        out["q4"] = q4(people)
    if (run / "pulse.json").exists():
        out["pulse"] = pulse(json.loads((run / "pulse.json").read_text(encoding="utf-8")))
    if dreem:
        out |= {"q8": q8(dreem), "q9": q9(dreem)}
    return out


def write(run: Path, out: Path) -> None:
    """docs/RESULTS.md, docs/results.json, docs/VALIDATION.md and the figures."""
    from . import figures, words

    n = numbers(run)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(n, indent=1, default=float), encoding="utf-8", newline="\n")
    (out / "RESULTS.md").write_text(words.results(n, run.name == "design"), encoding="utf-8", newline="\n")
    (out / "VALIDATION.md").write_text(validate.document(n["q10"]), encoding="utf-8", newline="\n")
    figures.draw(n, run, out / "figures")
    readme = out.parent / "README.md"
    # the table in the README is never typed by hand
    if readme.exists() and MARKS[0] in readme.read_text(encoding="utf-8"):
        before, rest = readme.read_text(encoding="utf-8").split(MARKS[0])
        readme.write_text(
            before + MARKS[0] + "\n" + words.summary(n) + "\n" + MARKS[1] + rest.split(MARKS[1])[1],
            encoding="utf-8",
            newline="\n",
        )
    print(f"Written: {out / 'RESULTS.md'}, {out / 'VALIDATION.md'}, {out / 'results.json'} and {out / 'figures'}")
