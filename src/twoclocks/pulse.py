"""An independent witness: both devices also measure the pulse, with light instead of electrodes.

Does it show the same clock jumps?

The brain signals and the time map are not used here, only the places where a jump is to be tested. The pulse wave needs
some time from the heart to the forehead and to the finger. This time changes with the position of the body, so the
pulse is less exact than the EEG.
"""

from __future__ import annotations

import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np
from scipy import signal

from . import clock, edf

RATE, BAND = 128, (0.7, 8.0)  # samples per second, Hz
WINDOW, STEP, REACH = 60, 30, 0.8  # seconds; with REACH, jumps up to about half a second can be seen
# seconds before and after a place that are used; windows needed on each side; similarity that a window needs
AROUND, LEAST, ALIKE = 2400.0, 10, 0.7


def lags(lab: edf.Channel, band: edf.Channel) -> tuple[np.ndarray, np.ndarray]:
    """How much later the pulse wave appears in the sleep lab's file: middle of the window (s), delay (s).

    Only windows that are similar enough.
    """

    def ready(c: edf.Channel) -> np.ndarray:
        x = signal.resample_poly(np.nan_to_num(c.data) - np.nanmedian(c.data), RATE, round(c.rate))
        return signal.sosfiltfilt(signal.butter(2, BAND, "bandpass", fs=RATE, output="sos"), x).astype(np.float32)

    x, y = ready(lab), ready(band)
    m, r = WINDOW * RATE, round(REACH * RATE)
    starts = np.arange(STEP * RATE, min(len(x), len(y)) - m - r, STEP * RATE)
    if len(starts) == 0:
        return np.zeros(0), np.zeros(0)
    c = np.concatenate([
        clock.Long(x[s[:, None] - r + np.arange(m + 2 * r)], m).similarity(y[s[:, None] + np.arange(m)])
        for s in np.array_split(starts, max(1, len(starts) // 200))
    ])
    if np.median(-c.min(1)) > np.median(c.max(1)):  # one of the two sensors is upside down
        c = -c
    place, height = clock.top(c)
    ok = height > ALIKE
    return (starts / RATE + WINDOW / 2)[ok], ((place - r) / RATE)[ok]


def step(t: np.ndarray, late: np.ndarray, at: float, silent: float = 0.0) -> dict | None:
    """The jump of the pulse at one place: a straight line with a step, through the windows before and after it."""
    before = (t > at - silent - AROUND) & (t < at - silent - WINDOW / 2)
    after = (t > at + WINDOW / 2) & (t < at + AROUND)
    if min(before.sum(), after.sum()) < LEAST:
        return None
    use = before | after
    x = np.stack([np.ones(use.sum()), (t[use] - at) / 3600, after[use]], 1).astype(float)
    weight, y = np.ones(use.sum()), late[use]
    for _ in range(20):  # single windows with a wrong peak must not decide: least absolute errors
        coef = np.linalg.lstsq(x * weight[:, None], y * weight, rcond=None)[0]
        weight = 1 / np.sqrt(np.maximum(np.abs(y - x @ coef), 0.002))
    return {"ms": float(1000 * coef[2]), "windows": [int(before.sum()), int(after.sum())]}


def witness(folder: Path, spec: dict, night: dict) -> dict:
    """All jumps of one night, and for comparison a place without one: the middle of the longest stretch between two."""
    lab, band = (Path(folder) / spec["files"][k].format(night=night["night"]) for k in ("reference", "device"))
    out: dict = {
        "night": night["night"],
        "pulse": "map" in night and "PSG_PULSE" in edf.header(lab).labels and "HB_PULSE" in edf.header(band).labels,
    }
    if not out["pulse"]:
        return out
    t, late = lags(
        edf.read(lab, ["PSG_PULSE"]).channels["PSG_PULSE"], edf.read(band, ["HB_PULSE"]).channels["HB_PULSE"]
    )
    jumps = night["map"]["jumps"]
    edges = [0.0, *(j["at"] for j in jumps), night["hours"] * 3600]

    # windows on the other side of a neighbouring jump do not count
    def between(a: float, b: float, at: float, silent: float = 0.0) -> dict | None:
        inside = (t > a) & (t < b)
        return step(t[inside], late[inside], at, silent)

    out["jumps"] = [
        {"at": j["at"], "eeg": 1000 * j["size"], "pulse": between(edges[i], edges[i + 2], j["at"], j["silent"])}
        for i, j in enumerate(jumps)
    ]
    a, b = max(zip(edges, edges[1:], strict=False), key=lambda e: e[1] - e[0])
    return out | {"quiet": between(a, b, (a + b) / 2)}


def run(study: Path, folder: Path, spec: dict, workers: int) -> list[dict]:
    """Every night of a finished study -> pulse.json next to its answers."""
    nights = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(study.glob("sub-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    ]
    with ProcessPoolExecutor(workers, multiprocessing.get_context("spawn")) as pool:
        rows = list(pool.map(witness, repeat(folder), repeat(spec), nights))
    (study / "pulse.json").write_text(json.dumps(rows), encoding="utf-8")
    return rows
