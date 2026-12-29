"""From delivered files to a data set that an algorithm team can use: check, align, store, and keep a record."""

from __future__ import annotations

import csv
import hashlib
import json
import multiprocessing
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy import signal

from . import __version__, clock, dashboard, delivery, edf, onda, quality, scores

STATUS = {"stop": "stopped", "ask": "question", "fixed": "ready"}


def code_version() -> str:
    """Version of this package, with the commit if it runs from a git folder."""
    try:
        commit = subprocess.run(
            ["git", "-C", str(Path(__file__).parent), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except OSError:
        commit = ""
    return __version__ + (f" ({commit})" if commit else "")


def on_reference(words: np.ndarray, m: clock.Alignment, epochs: int) -> np.ndarray:
    """Quality words of a device channel
    -> the same for the epochs of the reference (1 = silent where the device has nothing).
    """
    t = m.to_device((np.arange(epochs) + 0.5) * quality.EPOCH) / quality.EPOCH
    inside = np.isfinite(t) & (t >= 0) & (t < len(words))
    out = np.ones(epochs, int)
    out[inside] = words[t[inside].astype(int)]
    return out


def excerpt(n: delivery.Night, repaired: edf.Channel, seconds: float = 4.0) -> dict | None:
    """For the dashboard: a few seconds before and after the repair, where the clocks are furthest apart."""
    a, b = n.spec["pairs"][0]
    ref, dev = n.channels["reference"][a], n.channels["device"][b]
    w = n.map.curve[(n.map.curve[:, 3] > 0) & (n.map.curve[:, 2] > 0.85)]
    w = w[(w[:, 0] > 60) & (w[:, 0] < len(dev.data) / dev.rate - 60)]
    if len(w) == 0:
        return None
    at = float(w[np.abs(w[:, 1]).argmax(), 0])
    t = at + np.arange(-seconds, seconds, 1 / 64)
    keep = slice(int(seconds * 32), int(seconds * 96))
    sos = signal.butter(2, (0.5, 30), "bandpass", fs=64, output="sos")
    rows = [np.nan_to_num(clock.sample(c, t)) for c in (ref, dev, repaired)]
    rows = [signal.sosfiltfilt(sos, r)[keep] for r in rows]
    return {
        "at": at,
        "rate": 64,
        "channels": [a, b],
        "reference": np.round(rows[0], 1).tolist(),
        "as delivered": np.round(rows[1], 1).tolist(),
        "repaired": np.round(rows[2], 1).tolist(),
    }


def one(folder: Path, name: str, spec: dict, out: Path) -> dict:
    """Checks one night and stores it if nothing speaks against it -> its row in the register."""
    n = delivery.read_night(folder, name, spec)
    findings = delivery.inspect(n)
    worst = min((list(delivery.LEVELS).index(f.level) for f in findings), default=2)
    row: dict = {
        "night": name,
        "status": STATUS[list(delivery.LEVELS)[worst]],
        "findings": [f.__dict__ for f in findings],
        "files": n.marks,
        "marks": delivery.fingerprints(n),
        "start": str(n.start.get("reference") or ""),
        "person": n.person,
        "scored": bool(n.stages),
        "signals": [],
        "notes": [],
    }
    if not (n.map and n.map.same) or row["status"] == "stopped":
        return row
    m, seconds = n.map, max(len(c.data) / c.rate for c in n.channels["reference"].values())
    epochs = int(seconds // quality.EPOCH)
    repaired = {}
    for (_, b), sign in zip(spec["pairs"], m.signs, strict=True):
        c = clock.repair(n.channels["device"][b], m, seconds)
        repaired[b] = edf.Channel(c.data * sign, c.rate, c.unit, c.limits)
    for side, parts in (("reference", n.channels["reference"]), ("device", repaired)):
        rows = [
            onda.store(out, name, f"{side}_{i}" if i else side, "eeg", group)
            for i, group in enumerate(same_shape(parts))
        ]
        row["signals"] += rows
    words = (
        {a: n.words[a][:epochs] for a, _ in spec["pairs"]}
        | {b: on_reference(n.words[b], m, epochs) for _, b in spec["pairs"]}
    )
    stages = delivery.as_numbers(n)
    long = spec["scores"]["epoch"]
    row["notes"] += [
        onda.note(name, i * long, (i + 1) * long, "sleep stage", scores.STAGES[s] if s >= 0 else "not scored")
        for i, s in enumerate(stages)
    ]
    for c, w in words.items():
        for value in range(1, len(quality.WORDS)):
            row["notes"] += [
                onda.note(name, a * quality.EPOCH, b * quality.EPOCH, f"signal of {c}", quality.WORDS[value])
                for a, b in clock.runs(w == value, 1)
            ]
    row["notes"] += [
        onda.note(
            name,
            float(m.to_reference(j.at)) - max(j.silent, 1.0),
            float(m.to_reference(j.at)),
            "clock jump",
            f"{j.size * 1000:+.0f} ms",
        )
        for j in m.jumps
    ]
    total = m.to_reference(np.array([0.0, m.pieces[-1].stop - 1e-6])) - np.array([0.0, m.pieces[-1].stop])
    used = m.curve[m.curve[:, 3] > 0]
    row |= {
        "hours": seconds / 3600,
        "map": {
            "pieces": [p.__dict__ for p in m.pieces],
            "jumps": [j.__dict__ for j in m.jumps],
            "ratio": m.ratio,
            "rate": next(iter(n.channels["device"].values())).rate * m.ratio,
            "signs": m.signs,
            "anchors": m.anchors,
            "used": float(m.curve[:, 3].mean()),
            "noise": m.noise,
        },
        "clock": {
            "start": float(total[0]),
            "drift": float(np.median([p.drift for p in m.pieces]) * 1e6),
            "largest": float(np.abs(used[:, 1]).max()),
        },
        "curve": np.round(np.column_stack([used[::3, 0] / 3600, used[::3, 1] * 1000]), 4).tolist(),
        "line": (
            np.round(
                [[t / 3600, 1000 * float(m.to_reference(t) - t)] for p in m.pieces for t in (p.start, p.stop - 1e-6)], 4
            ).tolist()
        ),
        "quality": {c: "".join(map(str, w)) for c, w in words.items()},
        "stages": "".join(str(s) if s >= 0 else "-" for s in stages),
        "fit": n.fit,
        "excerpt": excerpt(n, repaired[spec["pairs"][0][1]]),
    }
    return row


def same_shape(parts: dict[str, edf.Channel]) -> list[dict[str, edf.Channel]]:
    """Channels with the same rate and length can share one file."""
    groups: dict[tuple, dict] = {}
    for k, c in parts.items():
        groups.setdefault((round(c.rate, 3), len(c.data)), {})[k] = c
    return list(groups.values())


def clocks(rows: list[dict]) -> str:
    """One line for every straight piece of a clock, for people who want to correct the original files on their own."""
    out = [["night", "rate", "start_s", "stop_s", "shift_ms", "drift_ppm", "jump_ms", "silent", "silent_s"]]
    for r in rows:
        jumps = {j["at"]: j for j in r.get("map", {}).get("jumps", [])}
        for p in r.get("map", {}).get("pieces", []):
            j = jumps.get(p["start"])
            out.append(
                [
                    r["night"],
                    f"{r['map']['rate']:.6g}",
                    f"{p['start']:.3f}",
                    f"{p['stop']:.3f}",
                    f"{1000 * p['shift']:.2f}",
                    f"{1e6 * p['drift']:.3f}",
                ]
                + ([f"{1000 * j['size']:.2f}", j["who"], f"{j['silent']:.0f}"] if j else ["", "", ""])
            )
    return "\n".join("\t".join(v) for v in out) + "\n"


def letters(rows: list[dict], spec: dict) -> str:
    """What the site has to know, night by night. Written for people who place electrodes, not for programmers."""
    out = [f"# Your nights: {spec['name']}", ""]
    done = [r for r in rows if r["status"] == "ready"]
    if done:
        out += [
            f"Thank you! {len(done)} of {len(rows)} nights are ready to use. You do not have to do anything for them.",
            "",
        ]
    for r in rows:
        open_points = [f for f in r["findings"] if f["level"] != "fixed"]
        if open_points:
            out += [
                f"## {r['night']}: "
                + ("we cannot use this night yet" if r["status"] == "stopped" else "we have a question"),
                "",
            ]
            out += [f"- **{f['where']}**: {f['what']} {f['do']} ({f['check']})" for f in open_points] + [""]
    return "\n".join(out)


def all_names(folder: Path, spec: dict) -> list[str]:
    """Nights in the list of people whose recording has arrived."""
    with (Path(folder) / spec["files"]["people"]).open(newline="", encoding="utf-8") as f:
        names = [r[spec["people"]["name"]] for r in csv.DictReader(f, delimiter="\t")]
    return [n for n in names if (Path(folder) / spec["files"]["reference"].format(night=n)).exists()]


def curate(folder: Path, spec_path: Path, names: list[str], out: Path, workers: int = 4, say=print) -> list[dict]:
    """Checks and stores all nights.

    In ``out``: the data set (Onda format), register.json with the record of every night, clocks.tsv, letters.md for the
    site, and dashboard.html.
    """
    spec, out = delivery.load_spec(spec_path), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    names = names or all_names(folder, spec)
    stamp = {
        "code": code_version(),
        "spec": spec["version"],
        "spec file": hashlib.sha256(Path(spec_path).read_bytes()).hexdigest()[:16],
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    rows, known = [], {}
    with ProcessPoolExecutor(workers, multiprocessing.get_context("spawn")) as pool:
        for r in pool.map(one, [Path(folder)] * len(names), names, [spec] * len(names), [out] * len(names)):
            twin = next((known[m] for m in r["marks"] if m in known), None)
            if twin:
                r["status"] = "stopped"
                shutil.rmtree(out / "samples" / onda.snake(r["night"]), ignore_errors=True)
                r["findings"].append(
                    delivery.Finding(
                        "F11",
                        "stop",
                        "device",
                        f"We already have this recording, under the name {twin}.",
                        "Please tell us which name is right.",
                    ).__dict__
                )
            known |= {m: r["night"] for m in r["marks"] if m not in known}
            r |= {"record": stamp}
            rows.append(r)
            say(
                f"{r['night']}: {r['status']}"
                + "".join(f"\n   {f['check']} {f['level']}: {f['what']}" for f in r["findings"])
            )
    good = [r for r in rows if r["status"] != "stopped"]
    onda.write_tables(out, [s for r in good for s in r["signals"]], [s for r in good for s in r["notes"]])
    for r in rows:
        del r["signals"], r["notes"]
    (out / "register.json").write_text(
        json.dumps({"name": spec["name"], "record": stamp, "nights": rows}, default=float), encoding="utf-8"
    )
    (out / "clocks.tsv").write_text(clocks(rows), encoding="utf-8", newline="\n")
    (out / "letters.md").write_text(letters(rows, spec), encoding="utf-8", newline="\n")
    (out / "dashboard.html").write_text(dashboard.page(rows, spec), encoding="utf-8", newline="\n")
    say(
        f"{len(good)} of {len(rows)} nights stored in {out}. Register, clock table, letters and dashboard are next to"
        " them."
    )
    return rows
