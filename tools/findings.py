"""Counts again what docs/FINDINGS.md says about the public recordings.

usage: python tools/findings.py --run runs/main --data data --workers 8

It reads the stored answers of the design and the test nights and looks once more into the signals (about ten minutes).
The questions to the site are not counted here: they are in the letters that ``twoclocks inspect data/boas`` writes.
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np

from twoclocks import clock, delivery, edf, quality, report, scores, sources

LONG = 60  # seconds: from here on it is a pause of a recording, not only a flat signal
CAUSES = (
    "both headband channels agree with each other, but not with the sleep lab",
    "only this headband channel is different",
    "the sleep lab's own neighbours do not agree",
    "similar after all, measured at the place of the time map",
)


def pauses(folder: Path, spec: dict, night: dict) -> list[dict]:
    """Stretches in the middle of the night in which no EEG channel of one device changes, and the clock jump there."""
    out = []
    for side, at in (("reference", 0), ("device", 1)):
        labels = [p[at] for p in spec["pairs"]]
        parts = [
            c
            for k, c in edf.read(folder / spec["files"][side].format(night=night["night"]), labels).channels.items()
            if k in labels
        ]
        rate, still = parts[0].rate, np.logical_and.reduce([np.append(np.diff(c.data) == 0, False) for c in parts])
        for a, b in clock.runs(still, int(LONG * rate)) / rate:
            if a > LONG and b < len(still) / rate - LONG:
                out.append({
                    "night": night["night"],
                    "side": side,
                    "seconds": b - a,
                    "jump": next((1000 * j["size"] for j in night["map"]["jumps"] if a - 90 < j["at"] < b + 90), None),
                })
    return out


def bad_epochs(folder: Path, spec: dict, night: dict) -> Counter:
    """The bad epochs of Q6 (the sleep lab sees another signal), by cause and by whether the headband noticed them."""
    n = delivery.measure(delivery.read_night(folder, night["night"], spec))
    lab = {k: clock.prepare(c) for k, c in n.channels["reference"].items()}
    band = {k: clock.prepare(c, n.map.ratio) for k, c in n.channels["device"].items()}
    long, count = quality.EPOCH * clock.RATE, Counter()

    def alike(x: np.ndarray, y: np.ndarray) -> float:
        return float((x * y).sum() / max(np.sqrt((x * x).sum() * (y * y).sum()), 1e-9))

    for pair, (a, b) in zip(n.pairs, spec["pairs"], strict=True):
        m = clock.align([pair], (n.map.ratio,))
        if not m.same:
            continue
        middle = (np.arange(len(n.words[b])) + 0.5) * quality.EPOCH
        i = np.abs(m.curve[:, 0][None] - middle[:, None]).argmin(1)
        j = (m.to_reference(middle) / quality.EPOCH).astype(int)
        ok = (np.abs(m.curve[i, 0] - middle) < 10) & (j >= 0) & (j < len(n.words[a])) & (m.curve[i, 2] < 0.3)
        ok[ok] &= n.words[a][j[ok]] == 0
        beside = a.replace("F", "C")  # C3 is next to F3, C4 is next to F4
        for e in np.flatnonzero(ok):
            t = round(float(n.map.to_reference(e * quality.EPOCH)) * clock.RATE)
            x, y = {k: v[max(t, 0) : t + long] for k, v in lab.items()}, {
                k: v[e * long : (e + 1) * long] for k, v in band.items()
            }
            if t < 0 or any(len(v) < long for v in (*x.values(), *y.values())):
                continue
            both = alike(*(y[p[1]] for p in spec["pairs"]))
            why = 3 if alike(x[a], y[b]) >= 0.3 else 2 if alike(x[a], x[beside]) < 0.3 else 0 if both >= 0.6 else 1
            count[CAUSES[why], bool(n.words[b][e])] += 1
    return count


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", type=Path, default=Path("runs/main"))
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument("--workers", type=int, default=8)
    a = p.parse_args()
    spec, parts = delivery.load_spec(a.spec), {k: report.load(a.run / k) for k in ("design", "test")}
    nights = [n for part in parts.values() for n in part[0]]

    print(
        f"BOAS: {len(nights)} nights, {len({report.pid(n) for n in nights})} people,"
        f" {sum(n['hours'] for n in nights):.0f} hours"
    )
    ends = [
        [1000 * (q["shift"] + q["drift"] * t) for q in n["map"]["pieces"] for t in (0, q["stop"] - q["start"])]
        for n in nights
    ]
    largest = np.array([np.abs(e).max() for e in ends])
    drift = np.array([
        np.average(
            [q["drift"] for q in n["map"]["pieces"]], weights=[q["stop"] - q["start"] for q in n["map"]["pieces"]]
        )
        * 1e6
        for n in nights
    ])
    print(
        f"  largest difference of the clocks: median {np.median(largest):.0f} ms, at most {largest.max():.0f} ms; more"
        f" than 20 ms in {np.sum(largest > 20)} nights, more than 100 ms in {np.sum(largest > 100)}"
    )
    print(f"  drift: median {np.median(drift):.1f} ppm, from {drift.min():.1f} to {drift.max():.1f}")
    jumps = [(n["night"], j) for n in nights for j in n["map"]["jumps"]]
    size = np.array([1000 * j["size"] for _, j in jumps])
    print(
        f"  {len(jumps)} jumps in {len({k for k, _ in jumps})} nights, {np.sum(size < 0)} of them negative,"
        f" {np.abs(size).min():.0f} to {np.abs(size).max():.0f} ms; silent there:"
        f" {dict(Counter(j['who'] for _, j in jumps))}"
    )
    with ProcessPoolExecutor(a.workers) as pool:
        rows = [r for found in pool.map(pauses, repeat(a.data / "boas"), repeat(spec), nights) for r in found]
        for side in ("reference", "device"):
            v = [r for r in rows if r["side"] == side]
            hit = [r["jump"] for r in v if r["jump"] is not None]
            print(
                f"  {side}: {len(v)} pauses of more than {LONG} s in {len({r['night'] for r in v})} nights, {len(hit)}"
                " with a jump"
                + (f" ({min(hit, key=abs):.0f} to {max(hit, key=abs):.0f} ms)" if hit else ""),
                [r["night"] for r in v if r["jump"] is None],
            )
        for n in nights:
            if any(f["check"] == "S4" for f in n["q5"]["untouched"]):  # wrong messages: the scores belong to this night
                human, program = (
                    np.array([int(c) if c.isdigit() else -1 for c in n["stages"][k]])
                    for k in ("human", "computer on PSG")
                )
                fits = {
                    k: scores.kappa(
                        human[max(0, k) : len(human) + min(0, k)], program[max(0, -k) : len(program) - max(0, k)]
                    )
                    for k in range(-130, 131)
                    if len(human) == len(program)
                }
                print(
                    f"  S4 in {n['night']}: {n['hours']:.1f} h; the scores fit the stages of the authors' program best"
                    f" when moved by {max(fits, key=fits.get)} epochs, kappa {max(fits.values()):.2f}"
                )
        why = sum(pool.map(bad_epochs, repeat(a.data / "boas"), repeat(spec), parts["test"][0]), Counter())
        lost = sum(v for (_, noticed), v in why.items() if not noticed)
        print(f"  bad epochs in the test nights: {sum(why.values())}, not noticed by the headband: {lost}")
        for k in CAUSES:
            print(
                f"    {why[k, False] / lost:4.0%} of the missed ones: {k} ({why[k, False]} missed, {why[k, True]}"
                " noticed)"
            )
        print(
            "    without the last two groups,"
            f" {sum(why[k, True] for k in CAUSES[:2]) / sum(why[k, s] for k in CAUSES[:2] for s in (True, False)):.0%}"
            " are noticed"
        )

    print("Four devices, one heart")
    for person in [q["person"] for part in parts.values() for q in part[1]]:
        rates = {d: float(sources.raw_ecg(a.data / "five", person, d).rate) for d in sources.DEVICES}
        q = next(q for part in parts.values() for q in part[1] if q["person"] == person)
        print(
            f"  {person}: header says {rates}; true rate of the others / rate in the header, seen from the NeXus:"
            f" {sorted({v['ratio'] for v in q['pairs'].values() if 'ratio' in v})}; drift of the FAROS"
            f" {[round(d) for d in q['pairs']['FAROS'].get('drift', [])]} ppm"
        )

    print("Dreem scores")
    for part in ("dodh", "dodo"):
        data = sources.dreem_scores(a.data / "dreem", part)
        starts = [int(np.flatnonzero(c >= 0)[0]) for _, c in data.values()]
        odd = {
            night[:8]: [
                k
                for k, v in scores.compare_files({f"expert {i + 1}": y for i, y in enumerate(files)}).items()
                if v["word"] != "fits"
            ]
            for night, (files, _) in data.items()
        }
        print(
            f"  {part}: {len(data)} nights; the computer's file starts later than the experts' files in"
            f" {sum(s > 0 for s in starts)} nights, by up to {max(starts) / 2:.0f} minutes; odd files:"
            f" {({k: v for k, v in odd.items() if v})}"
        )


if __name__ == "__main__":
    main()
