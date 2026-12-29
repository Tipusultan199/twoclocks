"""Made-up nights for the tests and for the demo. Nothing in them comes from a person.

They have only what the program looks at: rhythms that change with the sleep stage, a left and a right side of the head,
and two devices with their own clocks. No result of the study uses them.
"""

from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from scipy import fft

from . import edf
from .edf import Channel
from .faults import Disturbance, disturb
from .scores import BANDS, EPOCH

RATE = 128  # samples per second
# microvolts, for each stage (row) and band
SIZE = np.array([[12, 6, 14, 4, 7], [16, 10, 6, 4, 5], [32, 12, 6, 9, 4], [65, 14, 6, 6, 3], [15, 10, 5, 3, 4]])
EYES, CHIN = np.array([60, 25, 10, 12, 70]), np.array([20, 10, 7, 5, 2.5])  # microvolts, for each stage
RANGE = (-3200.0, 3200.0)
FIRST = datetime(2030, 1, 7, 22, 30)  # a date in the future, so nobody takes these nights for real ones


def stages(epochs: int, rng: np.random.Generator) -> np.ndarray:
    """A night in cycles, with short awakenings."""
    out, cycle = [0] * int(rng.integers(8, 20)), 0
    while len(out) < epochs:
        for stage, low, high in (
            (1, 2, 8),
            (2, 12, 35),
            (3, 8, max(10, 34 - 8 * cycle)),
            (2, 4, 16),
            (4, 5 + 3 * cycle, 16 + 6 * cycle),
        ):
            out += [stage] * int(rng.integers(low, high))
        cycle += 1
    night = np.array(out[:epochs])
    for at in np.flatnonzero(rng.random(epochs) < 0.04):
        night[at : at + rng.integers(1, 4)] = 0
    return night


def rhythm(size: np.ndarray, band: tuple[float, float], rng: np.random.Generator, rate: int = RATE) -> np.ndarray:
    """Noise in one frequency band; ``size`` gives its strength in every epoch."""
    n = len(size) * EPOCH * rate
    f = fft.rfftfreq(n, 1 / rate)
    inside = (f >= band[0]) & (f < band[1])
    spectrum = np.zeros(len(f), np.complex64)
    spectrum[inside] = rng.normal(size=inside.sum()) + 1j * rng.normal(size=inside.sum())
    x = fft.irfft(spectrum, n)
    return (x / x.std() * np.interp(np.arange(n) / (EPOCH * rate), np.arange(len(size)) + 0.5, size)).astype(np.float32)


def brain(stage: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    return sum(rhythm(SIZE[stage, k], band, rng) for k, band in enumerate(BANDS))


def night(
    epochs: int, seed: int, headband: Disturbance | None = None
) -> tuple[dict[str, dict[str, Channel]], np.ndarray]:
    """Channels of both devices, and the true sleep stages. ``headband`` describes the clock of the second device."""
    rng = np.random.default_rng(seed)
    stage = stages(epochs, rng)
    both, a, b = (brain(stage, rng) for _ in range(3))
    left, right = 0.6 * both + 0.8 * a, 0.6 * both + 0.8 * b

    def channel(x: np.ndarray, noise: float) -> Channel:
        return Channel((x + rng.normal(0, noise, len(x))).astype(np.float32), RATE, "uV", RANGE)

    reference = {
        "PSG_F3": channel(left, 2),
        "PSG_F4": channel(right, 2),
        "PSG_C3": channel(0.8 * left, 8),
        "PSG_C4": channel(0.8 * right, 8),
    }
    reference |= {
        "PSG_EOG": channel(rhythm(EYES[stage], (0.5, 2), rng), 3),
        "PSG_EMG": channel(rhythm(CHIN[stage], (10, 60), rng), 1),
    }
    device = {"HB_1": channel(left, 4), "HB_2": channel(right, 4)}
    return {
        "reference": reference,
        "device": {k: disturb(c, headband) for k, c in device.items()} if headband else device,
    }, stage


def write(
    folder: Path,
    name: str,
    spec: dict,
    channels: dict[str, dict[str, Channel]],
    stage: np.ndarray,
    start: datetime = FIRST,
) -> dict[str, Path]:
    """The files of one night, with the names of the agreement -> paths."""
    paths = {k: folder / v.format(night=name) for k, v in spec["files"].items()}
    paths["reference"].parent.mkdir(parents=True, exist_ok=True)
    for side, parts in channels.items():
        edf.write(paths[side], edf.Recording(parts, start))
    # the second file is only used by the study
    for path in (paths["scores"], Path(str(paths["scores"]).replace("acq-psg", "acq-headband"))):
        with path.open("w", newline="", encoding="utf-8") as f:
            table = csv.writer(f, delimiter="\t")
            table.writerow(["onset", "duration", spec["scores"]["column"], "stage_ai"])
            table.writerows([i * EPOCH, EPOCH, s, s] for i, s in enumerate(stage))
    return paths


def agreement(spec: dict) -> dict:
    """The agreement for real nights, changed to the shorter made-up ones."""
    sides = {
        k: {**spec[k], "rate": RATE, "device": f"made-up {what}"}
        for k, what in (("reference", "sleep lab"), ("device", "headband"))
    }
    return {
        **spec,
        "name": "Demo with made-up nights",
        "purpose": "Twelve made-up nights, nine of them with a mistake that happens in real studies.",
        "planned": 20,
        **sides,
        "limits": {**spec["limits"], "shortest_night": 1.5},
    }


def site(folder: Path, spec: dict, epochs: int = 240, seed: int = 7) -> dict[str, str]:
    """A delivery of twelve made-up nights -> what is special about each of them. ``spec`` comes from ``agreement``."""
    rng = np.random.default_rng(seed)
    story = {
        "night-01": "",
        "night-02": "",
        "night-03": "headband silent for 80 s, its clock is 180 ms off after that",
        "night-04": "left and right exchanged",
        "night-05": "",
        "night-06": "125 samples per second, but the header says 128",
        "night-07": "upload broke off",
        "night-08": "a name in the header",
        "night-09": "electrode falls off",
        "night-10": "scores 5 epochs late",
        "night-11": "headband of another night",
        "night-12": "night-02 delivered again",
    }
    clocks = [Disturbance(drift=float(d) * 1e-6) for d in rng.uniform(-40, 40, len(story))]
    starts = [FIRST + timedelta(days=i, minutes=int(m)) for i, m in enumerate(rng.integers(-60, 60, len(story)))]

    def one(i: int, name: str) -> None:
        clock, own = clocks[i], np.random.default_rng([seed, i])
        if name == "night-03":
            clock.breaks = [(0.45 * epochs * EPOCH, 80.18, 80.0)]
        if name == "night-06":
            clock.says = 128 / 125
        twin = name in ("night-02", "night-12")
        parts, stage = night(epochs, seed * 100 + (2 if twin else i + 1), clocks[1] if twin else clock)
        d = parts["device"]
        if name == "night-04":
            d["HB_1"], d["HB_2"] = d["HB_2"], d["HB_1"]
        if name == "night-09":
            at = int(0.55 * len(d["HB_2"].data))
            d["HB_2"].data[at:] = own.normal(0, 150, len(d["HB_2"].data) - at)
        if name == "night-10":
            stage = np.r_[np.zeros(5, int), stage[:-5]]
        if name == "night-11":
            parts["device"] = night(epochs, seed * 100 + 50, clock)[0]["device"]
        paths = write(folder, name, spec, parts, stage, starts[i])
        if name == "night-07":
            raw = paths["device"].read_bytes()
            paths["device"].write_bytes(raw[: int(0.6 * len(raw))])
        if name == "night-08":
            raw = bytearray(paths["device"].read_bytes())
            raw[8:88] = b"X F 02-MAR-1971 Doe_Jane".ljust(80)
            paths["device"].write_bytes(raw)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, range(len(story)), story))
    people = [(n, f"{1 if n == 'night-12' else i:02d}", "FM"[i % 2], 24 + 5 * i) for i, n in enumerate(story)]
    with (folder / spec["files"]["people"]).open("w", newline="", encoding="utf-8") as f:
        table = csv.writer(f, delimiter="\t")
        table.writerow([spec["people"]["name"], "pid", "sex", "age"])
        table.writerows(people)
    return story
