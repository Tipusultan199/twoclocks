"""The experiments. Every question of docs/ANALYSIS_PLAN.md has one function here.

Every night is done once, its answers are kept in one file.
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import multiprocessing
import os
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import yaml
from scipy import signal

from . import baselines, clock, delivery, faults, pipeline, quality, scores, sources
from .clock import Alignment
from .delivery import Night
from .edf import Channel


def used(a: Alignment) -> tuple[np.ndarray, np.ndarray]:
    """The windows that a time map is built on: device time, reference time."""
    w = a.curve[a.curve[:, 3] > 0]
    return w[:, 0], w[:, 0] + w[:, 1]


def spread(ms: np.ndarray, constant: float = 0.0) -> dict:
    e = np.abs(ms - constant)
    return {
        "constant": float(np.median(ms)),
        "median": float(np.median(e)),
        "q95": float(np.quantile(e, 0.95)),
        "q99": float(np.quantile(e, 0.99)),
        "over10": float(np.mean(e > 10)),
        "over20": float(np.mean(e > 20)),
    }


# ------------------------------------------------------------------ one night

METHODS: dict[str, Callable] = {"one shift": baselines.one_shift, "one line": baselines.one_line}


def q1_clocks(n: Night, sides: list[Alignment]) -> dict:
    """How far apart are the clocks in the published files, and what does each method leave?

    A map from one side of the head is tested on the other.
    """
    out = {}
    for name, pair, own, test in (("left", n.pairs[0], sides[0], sides[1]), ("right", n.pairs[1], sides[1], sides[0])):
        if not test.same:
            continue
        t, true = used(test)
        maps = {"TwoClocks": own, **{k: f([pair]) for k, f in METHODS.items()}}
        rows = {k: 1000 * (m.to_reference(t) - true) for k, m in maps.items() if m.same}
        out[name] = {"as published": spread(1000 * (t - true)), **{k: spread(e, np.median(e)) for k, e in rows.items()}}
    return out


def q2_known(n: Night, sides: list[Alignment], rng: np.random.Generator) -> dict:
    """Known errors are built into the headband's left channel.

    The truth is this error, on top of the map of the untouched right side.
    """
    ref, dev = n.pairs[0]
    d = faults.draw(rng, len(dev.data) / dev.rate)
    broken, test = faults.disturb(dev, d), sides[1]
    if not test.same:
        return {}
    t_old = used(test)[0]
    out: dict = {"start": d.start, "drift": d.drift * 1e6, "says": d.says}
    # pauses with a jump that this night had before
    natural = [(j.at - j.silent, j.at) for j in n.map.jumps] if n.map else []
    for name, f in {
        "TwoClocks": lambda p: clock.align(p),
        **{k: lambda p, g=g: g(p, d.start) for k, g in METHODS.items()},
    }.items():
        m = f([(ref, broken)])
        if not m.same:
            out[name] = {"refused": True}
            continue
        x = np.arange(10, len(broken.data) / broken.rate / (1 / d.says) - 10, 5.0)  # true seconds in the disturbed file
        old = d.old_time(x)
        seen = np.isfinite(old)
        near = np.searchsorted(t_old, np.where(seen, old, 0)).clip(1, len(t_old) - 1)
        seen &= np.minimum(np.abs(t_old[near] - old), np.abs(t_old[near - 1] - old)) < 20
        e = 1000 * (m.to_reference(x[seen] * d_rate(m, d)) - test.to_reference(old[seen]))
        row = spread(e, np.median(e))
        if name == "TwoClocks":
            windows = np.sort(x[seen])
            real = d.jumps()
            edges = [0.0, *(at for at, _ in real), np.inf]
            row["jumps"] = []
            for i, (at, size) in enumerate(real):
                before, after = (
                    np.sum((windows > a) & (windows < b)) * 5 for a, b in ((edges[i], at), (at, edges[i + 2]))
                )
                hit = next((j for j in m.jumps if abs(j.at - at) < 30 and abs(j.size - size) < 0.010), None)
                row["jumps"].append({
                    "size": size,
                    "silent": d.breaks[i][2],
                    "visible": bool(min(before, after) >= 150),
                    "found": hit is not None,
                    "late": hit.at - at if hit else None,
                    "wrong": hit.size - size if hit else None,
                })
            old_of = lambda j: float(d.old_time(np.array([j.at - j.silent - 1.0]))[0])  # noqa: E731
            row["false"] = [
                j.size
                for j in m.jumps
                if all(abs(j.at - at) >= 60 for at, _ in real)
                and not any(begin - 300 < old_of(j) < end + 300 for begin, end in natural)
            ]
        out[name] = row
    return out


def d_rate(m: Alignment, d: faults.Disturbance) -> float:
    """True seconds in the disturbed file
    -> the seconds that a method counts, if it did not notice the wrong rate in the header.
    """
    return 1 / d.says / m.ratio


def q3_wrong(n: Night, others: list[tuple[str, bool, list]]) -> list[dict]:
    """The headband's recording next to the sleep lab's recording of another night. It must be refused."""
    out = []
    for name, same_person, refs in others:
        a = clock.align([(r, d) for r, (_, d) in zip(refs, n.pairs, strict=True)])
        out.append({"other": name, "same person": same_person, "accepted": a.same, "anchors": a.anchors})
    return out


def q5_delivery(n: Night, other: Night | None, seed: list[int]) -> dict:
    """What do the checks say about the untouched night, and do they find mistakes that were built in?"""
    plain = delivery.inspect(n)
    base = {(f.check, f.where) for f in plain}
    out: dict = {
        "untouched": [f.__dict__ for f in plain],
        "crossed": n.cross,
        "inner": n.inner,
        "scores fit": n.fit,
        "good": {k: float(np.mean(v == 0)) for k, v in n.words.items()},
        "faults": {},
    }
    if not (n.map and n.map.same and other):
        return out
    for i, (name, (check, build)) in enumerate(faults.FAULTS.items()):
        new = [
            f
            for f in delivery.inspect(build(n, np.random.default_rng([*seed, i]), other))
            if (f.check, f.where) not in base
        ]
        out["faults"][name] = {
            "check": check,
            "found": any(f.check == check for f in new),
            "also": sorted({f.check for f in new if f.check != check}),
            "message": next((f"{f.what} {f.do}".strip() for f in new if f.check == check), ""),
        }
    return out


def q6_quality(n: Night, sides: list[Alignment]) -> dict:
    """Does the headband alone know when its signal is bad?

    The truth: does the sleep lab see the same signal at this moment?
    """
    count = np.zeros((3, len(quality.WORDS)), int)  # similar, in between, not similar
    for (a, b), m in zip(n.spec["pairs"], sides, strict=True):
        if not m.same:
            continue
        ref, dev = n.words[a], n.words[b]
        middle = (np.arange(len(dev)) + 0.5) * quality.EPOCH
        i = np.abs(m.curve[:, 0][None] - middle[:, None]).argmin(1)
        r = m.curve[i, 2]
        j = (m.to_reference(middle) / quality.EPOCH).astype(int)
        ok = (np.abs(m.curve[i, 0] - middle) < 10) & (j >= 0) & (j < len(ref))
        ok[ok] &= ref[j[ok]] == 0  # only where the sleep lab's channel is good
        for row, group in enumerate((r > 0.6, (r <= 0.6) & (r >= 0.3), r < 0.3)):
            count[row] += np.bincount(dev[ok & group], minlength=len(quality.WORDS))
    return {"counts": count.tolist()}


SLOW, SPINDLE, ALL = (0.5, 4.0), (11.0, 16.0), (0.5, 30.0)
LAGS = 16  # samples at 64 per second: the small model sees a quarter of a second before and after


def q7_use(n: Night, sides: list[Alignment]) -> tuple[dict, dict]:
    """What does the repair change for somebody who compares the two signals, or trains a model on them?"""
    out, store = {}, {}
    seconds = len(n.pairs[0][0].data) / n.pairs[0][0].rate
    epochs = int(seconds // quality.EPOCH)
    fine = {}
    # the map comes from the other side of the head
    for state, maps in {"as published": None, "repaired": [sides[1], sides[0]]}.items():
        good, signals = np.ones(epochs, bool), []
        for i, (ref, dev) in enumerate(n.pairs):
            if maps is None:
                x = clock.repair(dev, Alignment(True, [clock.Piece(0, seconds, 0.0, 0.0)]), seconds, 64).data
            else:
                x = clock.repair(dev, maps[i], seconds, 64).data
            y = clock.repair(ref, Alignment(True, [clock.Piece(0, seconds, 0.0, 0.0)]), seconds, 64).data
            signals.append((np.nan_to_num(y), np.nan_to_num(x)))
            good &= n.words[n.spec["pairs"][i][0]][:epochs] == 0
            place = np.clip(
                (n.map.to_device((np.arange(epochs) + 0.5) * quality.EPOCH) / quality.EPOCH),
                0,
                len(n.words[n.spec["pairs"][i][1]]) - 1,
            )
            good &= np.where(
                np.isfinite(place), n.words[n.spec["pairs"][i][1]][np.nan_to_num(place).astype(int)] == 0, False
            )
        out[state] = {}
        for name, band in (("slow waves", SLOW), ("spindle band", SPINDLE), ("0.5 to 30 Hz", ALL)):
            sos = signal.butter(3, band, "bandpass", fs=64, output="sos")
            r = []
            for y, x in signals:
                a, b = (
                    signal.sosfiltfilt(sos, v)[: epochs * 64 * quality.EPOCH].reshape(epochs, -1)[good] for v in (y, x)
                )
                r.append((a * b).sum(1) / np.maximum(np.sqrt((a**2).sum(1) * (b**2).sum(1)), 1e-9))
            r = np.concatenate(r)
            out[state][name] = {
                "median": float(np.median(r)) if len(r) else None,
                "over half": float(np.mean(r > 0.5)) if len(r) else None,
            }
        fine[state] = signals, good
    # everything that a linear model needs: products of the headband (2 channels, 33 lags) with itself and with the
    # sleep lab's F3 and F4
    sos = signal.butter(3, ALL, "bandpass", fs=64, output="sos")
    for state, (signals, good) in fine.items():
        clean = np.repeat(good, 64 * quality.EPOCH)
        x = np.stack([signal.sosfiltfilt(sos, s[1])[: len(clean)] for s in signals])
        y = np.stack([signal.sosfiltfilt(sos, s[0])[: len(clean)] for s in signals])
        x, y = (
            (
                np.clip(v / np.maximum(1.48 * np.median(np.abs(v[:, clean]), 1, keepdims=True), 1e-6), -8, 8)
                if clean.any()
                else v
            )
            for v in (x, y)
        )
        ids = np.flatnonzero(clean[LAGS : len(clean) - LAGS]) + LAGS
        xx, xy, yy = np.zeros((2 * (2 * LAGS + 1),) * 2), np.zeros((2 * (2 * LAGS + 1), 2)), np.zeros(2)
        for part in np.array_split(ids, max(1, len(ids) // 200_000)):
            f = np.concatenate([x[:, part + k] for k in range(-LAGS, LAGS + 1)])
            xx += f @ f.T
            xy += f @ y[:, part].T
            yy += (y[:, part] ** 2).sum(1)
        tag = "repaired" if state == "repaired" else "published"
        store |= {f"xx_{tag}": xx, f"xy_{tag}": xy, f"yy_{tag}": yy}
    return out, store


def stage_columns(folder: Path, name: str, spec: dict) -> dict:
    """Stages of this night, one digit per epoch: human consensus, computer on the lab's and the headband's signals."""

    def column(which: str, key: str) -> str:
        path = folder / spec["files"]["scores"].format(night=name).replace("acq-psg", f"acq-{which}")
        if not path.exists():
            return ""
        with path.open(newline="", encoding="utf-8") as f:
            return "".join(
                v if v in "01234" and v else "-"
                for v in (row.get(key, "") for row in csv.DictReader(f, delimiter="\t"))
            )

    return {
        "human": column("psg", "stage_hum"),
        "computer on PSG": column("psg", "stage_ai"),
        "computer on headband": column("headband", "stage_ai"),
    }


def one_night(name: str, others: list[tuple[str, bool]], folder: str, spec: dict, seed: int, out: str) -> str:
    """All questions for one night."""
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    begun, root = time.time(), Path(folder)
    number = int("".join(c for c in name if c.isdigit()) or 0)
    n = delivery.measure(delivery.read_night(root, name, spec))
    partners, other = [], None
    for o, same in others:
        p = delivery.read_night(root, o, spec)
        if p.complete():
            partners.append((o, same, [a for a, _ in p.pairs]))
            other = p
    other = other and delivery.measure(other)
    result: dict = {
        "night": name,
        "person": n.person,
        "marks": n.marks,
        "hours": max((len(c.data) / c.rate for c in n.channels.get("reference", {}).values()), default=0) / 3600,
    }
    if n.map and n.map.same:
        sides = [clock.align([p], (n.map.ratio,)) for p in n.pairs]
        m = n.map
        result |= {
            "map": {
                "pieces": [p.__dict__ for p in m.pieces],
                "jumps": [j.__dict__ for j in m.jumps],
                "ratio": m.ratio,
                "noise": m.noise,
                "anchors": m.anchors,
                "signs": m.signs,
                "used": float(m.curve[:, 3].mean()),
            },
            "sides": [
                {"same": s.same, "pieces": [p.__dict__ for p in s.pieces], "jumps": [j.__dict__ for j in s.jumps]}
                for s in sides
            ],
            "q1": q1_clocks(n, sides),
            "q2": q2_known(n, sides, np.random.default_rng([seed, number, 2])),
            "q6": q6_quality(n, sides),
        }
        if all(s.same for s in sides):
            result["q7"], store = q7_use(n, sides)
            (_, b), sign = spec["pairs"][0], m.signs[0]
            c = clock.repair(n.channels["device"][b], m, result["hours"] * 3600)
            result["excerpt"] = pipeline.excerpt(n, Channel(c.data * sign, c.rate, c.unit, c.limits))
            np.savez_compressed(
                Path(out) / f"{name}.npz",
                curve=m.curve.astype(np.float32),
                left=sides[0].curve.astype(np.float32),
                right=sides[1].curve.astype(np.float32),
                **{k: v.astype(np.float64) for k, v in store.items()},
            )
    result |= {
        "q3": q3_wrong(n, partners) if n.complete() else [],
        "q5": q5_delivery(n, other, [seed, number, 5]),
        "stages": stage_columns(root, name, spec),
    }
    result["seconds"] = time.time() - begun
    path = Path(out) / f"{name}.json"
    path.with_suffix(".part").write_text(json.dumps(result, default=float), encoding="utf-8")
    path.with_suffix(".part").replace(path)
    return name


# ------------------------------------------------------------------ other data


def q4_devices(person: str, folder: str) -> dict:
    """Four devices, one heart: is our map the published one, and do the maps of three devices fit together?"""
    root, names = Path(folder), list(sources.DEVICES)
    raw = {d: sources.raw_ecg(root, person, d) for d in names}
    out: dict = {"person": person, "pairs": {}, "loops": {}}
    begun = time.time()
    maps = {(a, b): clock.align([(raw[a], raw[b])]) for a, b in itertools.combinations(names, 2)}
    out["seconds"] = (time.time() - begun) / len(maps)
    expert = {d: clock.align([(sources.aligned_ecg(root, person, d), raw[d])]) for d in names}

    # seconds as the header of the device's file counts them -> seconds of the reference's file
    def go(m: Alignment, t: np.ndarray) -> np.ndarray:
        return m.to_reference(t / m.ratio)

    for d in names[1:]:
        m = maps["NEXUS", d]
        row = {"same": m.same, "expert": expert[d].same and expert["NEXUS"].same}
        if row["same"] and row["expert"]:
            t = used(m)[0] * m.ratio
            e = 1000 * (go(expert[d], t) - go(expert["NEXUS"], go(m, t)))
            row |= {
                "ratio": m.ratio,
                "shift": m.pieces[0].shift,
                "drift": [p.drift * 1e6 for p in m.pieces],
                "jumps": [j.__dict__ for j in m.jumps],
                "against expert": spread(e, np.median(e)),
                "raw": spread(1000 * (go(m, t) - t - np.median(go(m, t) - t))),
            }
        out["pairs"][d] = row
    for a, b, c in itertools.combinations(names, 3):
        if maps[a, b].same and maps[a, c].same and maps[b, c].same:
            t = used(maps[b, c])[0] * maps[b, c].ratio
            there = go(maps[b, c], t)
            inside = used(maps[a, b])[0] * maps[a, b].ratio
            t, there = (v[(there > inside.min()) & (there < inside.max())] for v in (t, there))
            if len(t) > 20:
                e = 1000 * (go(maps[a, b], there) - go(maps[a, c], t))
                out["loops"][f"{a}-{b}-{c}"] = spread(e)
    return out


def q8_scorers(folder: str, part: str, seed: int) -> dict:
    """Five experts per night: which score files are odd, and how should money for scoring be spent?"""
    nights = sources.dreem_scores(Path(folder), part)
    rng = np.random.default_rng([seed, 8])
    names = list(nights)
    odd, faulty, rows = [], {"moved": [], "other night": []}, []
    for i, (night, (y, computer)) in enumerate(nights.items()):
        files = {f"expert {k + 1}": y[k] for k in range(5)}
        plain = scores.compare_files(files)
        odd += [{"night": night[:8], "file": k, **v} for k, v in plain.items() if v["word"] != "fits"]
        k = int(rng.integers(5))
        late = int(rng.integers(2, 41) * rng.choice([-1, 1]))
        moved = np.r_[np.zeros(late, int), y[k][:-late]] if late > 0 else np.r_[y[k][-late:], np.zeros(-late, int)]
        got = scores.compare_files({**files, f"expert {k + 1}": moved})[f"expert {k + 1}"]
        faulty["moved"].append({
            "late": late,
            "word": got["word"],
            "found": got["late"],
            "was": plain[f"expert {k + 1}"]["word"],
            "kappa": got["kappa"],
        })
        alien = nights[names[(i + 7) % len(names)]][0][k]
        alien = np.r_[alien, np.zeros(max(0, y.shape[1] - len(alien)), int)][: y.shape[1]]
        got = scores.compare_files({**files, f"expert {k + 1}": alien})[f"expert {k + 1}"]
        faulty["other night"].append({"word": got["word"], "was": plain[f"expert {k + 1}"]["word"]})
        ok = (y >= 0).all(0) & (computer >= 0)
        z, m = y[:, ok], computer[ok]
        for a, b, judge in itertools.permutations(range(5), 3):
            c = next(k for k in range(5) if k not in (a, b, judge))
            ask = z[a] != m
            chance = np.zeros(len(m), bool)
            chance[rng.permutation(len(m))[: ask.sum()]] = True
            three = scores.consensus(z[[a, b, c]])
            two = np.where(z[a] == z[b], z[a], np.where(z[c] == z[b], z[b], z[a]))
            final = {
                "computer alone": (m, 0.0),
                "one expert": (z[a], 1.0),
                "one expert, second look at random epochs": (
                    np.where(chance, two, z[a]),
                    1 + ask.mean() + np.mean(chance & (z[a] != z[b])),
                ),
                "one expert, second look where the computer disagrees": (
                    scores.third_opinion(z[a], z[b], m, ask),
                    1 + ask.mean(),
                ),
                "two experts, a third decides": (two, 2 + np.mean(z[a] != z[b])),
                "three experts": (three, 3.0),
            }
            rows.append(
                {"night": night[:8], **{k: (scores.kappa(v, z[judge]), float(cost)) for k, (v, cost) in final.items()}}
            )
    pairs = [scores.kappa(y[a], y[b]) for y, _ in nights.values() for a, b in itertools.combinations(range(5), 2)]
    per_night = {
        k: [[float(np.mean([r[k][j] for r in rows if r["night"] == n[:8]])) for j in (0, 1)] for n in names]
        for k in rows[0]
        if k != "night"
    }
    return {
        "part": part,
        "nights": len(nights),
        "odd files": odd,
        "faults": faulty,
        "budget": per_night,
        "pair kappa": pairs,
    }


# ------------------------------------------------------------------ the whole study


def split(config: dict, part: str, data: Path) -> tuple[list[tuple[str, str]], list[str], str]:
    """Nights with their person, people of the five-device data, and the part of the Dreem scores."""
    nights = sources.all_nights(data / "boas")
    design = config["design"]
    inside = part == "design"
    people = (
        [f"x{k:03d}" for k in range(1, 14)]
        if config[part]["people"] == "all others" or inside
        else config[part]["people"]
    )
    return (
        [(n, p) for n, p in nights if (n in design["nights"]) == inside],
        [p for p in people if (p in design["people"]) == inside],
        config[part]["dreem"],
    )


def run(config_path: Path, data: Path, out: Path, part: str, workers: int, say: Callable = print) -> None:
    """Downloads what is missing, does what is not done yet."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    spec = delivery.load_spec(config_path.parent.parent / config["spec"])
    folder = out / part
    folder.mkdir(parents=True, exist_ok=True)
    nights, people, dreem = split(config, part, data)
    about = {
        "part": part,
        "code": pipeline.code_version(),
        "config": hashlib.sha256(config_path.read_bytes()).hexdigest()[:16],
        "started": time.strftime("%Y-%m-%d %H:%M"),
    }
    if not (folder / "about.json").exists():
        (folder / "about.json").write_text(json.dumps(about), encoding="utf-8")
    say(f"{part}: {len(nights)} nights, {len(people)} people with four devices, Dreem {dreem}. Downloads first.")
    sources.get_nights(data / "boas", [n for n, _ in nights])
    sources.get_people(data / "five", people)
    say("Downloads are complete.")
    jobs = {}
    context = multiprocessing.get_context("spawn")
    names = [n for n, _ in nights]
    with ProcessPoolExecutor(workers, context) as pool:
        if not (folder / "dreem.json").exists():
            jobs[pool.submit(q8_scorers, str(data / "dreem"), dreem, config["seed"])] = folder / "dreem.json"
        for p in people:
            if not (folder / f"{p}.json").exists():
                jobs[pool.submit(q4_devices, p, str(data / "five"))] = folder / f"{p}.json"
        for i, (n, person) in enumerate(nights):
            if (folder / f"{n}.json").exists():
                continue
            own = [(o, True) for o, p in nights if p == person and o != n][:1]
            rest = [
                (names[(i + k) % len(names)], False)
                for k in (5, 11, 17, 23, 29)
                if nights[(i + k) % len(names)][1] != person
            ]
            jobs[
                pool.submit(
                    one_night,
                    n,
                    (own + rest)[: config["wrong_partners"]],
                    str(data / "boas"),
                    spec,
                    config["seed"],
                    str(folder),
                )
            ] = n
        begun, failed = time.time(), []
        for k, job in enumerate(as_completed(jobs), 1):
            name = jobs[job] if isinstance(jobs[job], str) else jobs[job].stem
            try:
                answer = job.result()
                if isinstance(jobs[job], Path):
                    jobs[job].write_text(json.dumps(answer, default=float), encoding="utf-8")
                say(f"{time.time() - begun:6.0f} s  {k} of {len(jobs)}  {name}")
            except Exception as problem:  # the others go on; the end of the run says what is missing
                failed.append(name)
                say(
                    f"{time.time() - begun:6.0f} s  {k} of {len(jobs)}  {name} FAILED: {type(problem).__name__}:"
                    f" {problem}"
                )
    say(
        f"Finished. {len(failed)} without an answer: {', '.join(failed)}"
        if failed
        else "Finished. Everything has an answer."
    )
