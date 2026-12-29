"""Known errors, built into real recordings: only with them it is certain what a method should find."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta

import numpy as np

from .clock import sample
from .delivery import Night
from .edf import Channel


@dataclass
class Disturbance:
    """What was done to a device's recording.

    Old time = the time in the untouched file, new time = the time in the disturbed file.
    """

    start: float = 0.0  # seconds cut away at the start
    drift: float = 0.0  # seconds per second: the disturbed clock runs faster
    # old time, old seconds that are lost, seconds without signal in the new file
    breaks: list[tuple[float, float, float]] = field(default_factory=list)
    says: float = 1.0  # rate in the new header / true rate

    def old_time(self, t: np.ndarray) -> np.ndarray:
        """New time (true seconds) -> old time. NaN inside the silent parts."""
        t = np.asarray(t, float)
        old, new = self.start, 0.0
        out = np.full(t.shape, np.nan)
        for at, lost, silent in [*self.breaks, (np.inf, 0.0, 0.0)]:
            long = (at - old) * (1 + self.drift)
            inside = (t >= new) & (t < new + long)
            out[inside] = old + (t[inside] - new) / (1 + self.drift)
            old, new = at + lost, new + long + silent
        return out

    def jumps(self) -> list[tuple[float, float]]:
        """New time (end of the silence) and size of every clock jump.

        The size is the old time by the new line minus the old time by the line before.
        """
        out, old, new = [], self.start, 0.0
        for at, lost, silent in self.breaks:
            new += (at - old) * (1 + self.drift) + silent
            old = at + lost
            out.append((new, lost - silent / (1 + self.drift)))
        return out


def draw(rng: np.random.Generator, seconds: float) -> Disturbance:
    """A random set of clock errors.

    A start that is up to two hours off, a drift of up to 300 ppm, and up to three breaks of 20 ms to 60 s.
    """
    d = Disturbance(
        start=float(rng.uniform(0, min(7200, seconds / 3))) if rng.random() < 0.7 else 0.0,
        drift=float(rng.uniform(-300, 300)) * 1e-6,
    )
    for at in np.sort(rng.uniform(d.start + 1200, max(seconds - 1200, d.start + 1200), rng.integers(0, 4))):
        size = float(np.exp(rng.uniform(np.log(0.02), np.log(60))))
        if d.breaks and at - d.breaks[-1][0] - d.breaks[-1][1] < 1200:
            continue
        # half of the breaks leave a silent stretch, the others no trace
        silent = float(rng.uniform(5, 120)) if rng.random() < 0.5 else 0.0
        way = size if silent == 0 or rng.random() < 0.5 or silent < size else -size
        d.breaks.append((float(at), silent + way, silent))
    if rng.random() < 0.25:
        d.says = float(rng.choice([128 / 125, 32 / 25]))  # 256 in the header, but recorded with 250 or 200
    return d


def disturb(c: Channel, d: Disturbance) -> Channel:
    """The channel as a device with these clock errors would have stored it."""
    old = len(c.data) / c.rate
    long = (old - d.start) * (1 + d.drift) + sum(silent - lost * (1 + d.drift) for _, lost, silent in d.breaks)
    rate = c.rate / d.says
    x = sample(c, d.old_time(np.arange(int(long * rate)) / rate))
    return Channel(np.where(np.isfinite(x), x, 0.0).astype(np.float32), c.rate, c.unit, c.limits)


# ------------------------------------------------------------------ mistakes that happen when a site delivers a night

FAULTS: dict[str, tuple[str, Callable]] = {}  # name -> check that should find it, function


def fault(name: str, check: str):
    def add(function):
        FAULTS[name] = check, function
        return function

    return add


def with_device(n: Night, change: Callable[[Channel], Channel], only: str | None = None) -> Night:
    """The night with changed headband channels."""
    parts = {k: change(c) if only in (None, k) else c for k, c in n.channels["device"].items()}
    return n.copy(
        channels={**n.channels, "device": parts},
        words={k: v for k, v in n.words.items() if k not in parts or only not in (None, k)},
    )


class Shorter:
    """A header that promises more than the file holds."""

    def __init__(self, head, share: float):
        self.__dict__.update(head.__dict__)
        self.whole = int(head.said * share)


@fault("upload broke off", "F1")
def _(n, rng, other):
    side = str(rng.choice(["reference", "device"]))
    return n.copy(heads={**n.heads, side: Shorter(n.heads[side], rng.uniform(0.2, 0.98))})


@fault("name and birth date in the header", "F2")
def _(n, rng, other):
    side = str(rng.choice(["reference", "device"]))
    return n.copy(
        patient={**n.patient, side: str(rng.choice(["Doe_Jane 12-MAR-1961", "sub-1 M 04.11.1970 J. Doe", "DOE, JOHN"]))}
    )


@fault("channel missing", "F3")
def _(n, rng, other):
    name = str(rng.choice(["PSG_F4", "PSG_EMG", "HB_2"]))
    side = "device" if name == "HB_2" else "reference"
    return n.copy(
        labels={**n.labels, side: [c for c in n.labels[side] if c != name]},
        channels={**n.channels, side: {k: v for k, v in n.channels[side].items() if k != name}},
    )


@fault("channel has another name", "F3")
def _(n, rng, other):
    old, new = [("PSG_F3", "F3-M2"), ("PSG_F4", "EEG F4"), ("HB_1", "AF7")][rng.integers(3)]
    side = "device" if old == "HB_1" else "reference"
    return n.copy(
        labels={**n.labels, side: [new if c == old else c for c in n.labels[side]]},
        channels={**n.channels, side: {k: v for k, v in n.channels[side].items() if k != old}},
    )


@fault("wrong sampling rate in the header", "F4")
def _(n, rng, other):
    d = Disturbance(says=float(rng.choice([128 / 125, 32 / 25])))
    return with_device(n, lambda c: disturb(c, d))


@fault("values in millivolts, header says microvolts", "F5")
def _(n, rng, other):
    return with_device(
        n, lambda c: Channel(c.data / 1000, c.rate, c.unit, (c.limits[0] / 1000, c.limits[1] / 1000))
    ).copy(map=n.map, cross=n.cross)


@fault("headband of another night", "F6")
def _(n, rng, other):
    parts = other.channels["device"]
    return n.copy(
        channels={**n.channels, "device": parts},
        words={
            **{k: v for k, v in n.words.items() if k not in parts},
            **{k: other.words[k] for k in parts if k in other.words},
        },
    )


@fault("left and right exchanged", "F7")
def _(n, rng, other):
    a, b = n.spec["pairs"][0][1], n.spec["pairs"][1][1]
    d = n.channels["device"]
    return n.copy(
        channels={**n.channels, "device": {**d, a: d[b], b: d[a]}}, words={**n.words, a: n.words[b], b: n.words[a]}
    )


@fault("one channel upside down", "F8")
def _(n, rng, other):
    name = n.spec["pairs"][rng.integers(2)][1]
    new = with_device(n, lambda c: Channel(-c.data, c.rate, c.unit, (-c.limits[1], -c.limits[0])), only=name)
    return new.copy(words=n.words)


def some_time(n: Night, rng: np.random.Generator) -> float:
    """A moment in the middle of the time in which both devices have a usable signal.

    Where a device is silent, nobody can find a break.
    """
    c = n.map.curve
    return float(np.quantile(c[c[:, 3] > 0, 0], rng.uniform(0.2, 0.8)))


@fault("2 to 30 seconds lost without a trace", "F9")
def _(n, rng, other):
    d = Disturbance(breaks=[(some_time(n, rng), float(rng.uniform(2, 30)), 0.0)])
    return with_device(n, lambda c: disturb(c, d))


@fault("pause with a wrong length (50 to 500 ms)", "F9")
def _(n, rng, other):
    silent = float(rng.uniform(20, 200))
    d = Disturbance(breaks=[(some_time(n, rng), silent + float(rng.choice([-1, 1]) * rng.uniform(0.05, 0.5)), silent)])
    return with_device(n, lambda c: disturb(c, d))


@fault("start time one hour off (daylight saving)", "F10")
def _(n, rng, other):
    return n.copy(start={**n.start, "device": n.start["device"] + timedelta(hours=float(rng.choice([-1, 1])))})


@fault("same night delivered under a second name", "F11")
def _(n, rng, other):
    from .delivery import fingerprints

    return n.copy(known={mark: "another-night" for mark in fingerprints(n)})


@fault("recording ends after 2 to 3.5 hours", "F12")
def _(n, rng, other):
    keep = float(rng.uniform(0.5, 0.875)) * n.spec["limits"]["shortest_night"] * 3600  # agreed are 4 hours
    new = with_device(n, lambda c: Channel(c.data[: int(keep * c.rate)], c.rate, c.unit, c.limits))
    return new.copy(
        map=n.map,
        cross=n.cross,
        words={k: v[: int(keep / 30)] if k in new.channels["device"] else v for k, v in n.words.items()},
    )


@fault("last part of the night not scored", "S1")
def _(n, rng, other):
    return n.copy(stages=n.stages[: -int(rng.integers(10, 240))])


@fault("scores with other codes (REM = 5)", "S2")
def _(n, rng, other):
    return n.copy(stages=["5" if s == "4" else s for s in n.stages])


@fault("scores 1 to 20 minutes late or early", "S3")
def _(n, rng, other):
    k = int(rng.integers(2, 41) * rng.choice([-1, 1]))
    return n.copy(stages=["0"] * k + n.stages[:-k] if k > 0 else n.stages[-k:] + ["0"] * -k)


@fault("scores of another night", "S4")
def _(n, rng, other):
    long = len(n.stages)
    return n.copy(stages=(other.stages + ["0"] * long)[:long])


@fault("electrode falls off (noise or silence)", "Q1")
def _(n, rng, other):
    name, share, way = n.spec["pairs"][rng.integers(2)][1], rng.uniform(0.2, 0.6), rng.integers(2)

    def change(c: Channel) -> Channel:
        x, at = c.data.copy(), int(len(c.data) * share)
        x[at:] = c.limits[0] if way else rng.normal(0, 300, len(x) - at)
        return Channel(x, c.rate, c.unit, c.limits)

    return with_device(n, change, only=name).copy(map=n.map, cross=n.cross)


@fault("mains hum (cable next to the bed)", "Q1")
def _(n, rng, other):
    name = n.spec["pairs"][rng.integers(2)][1]
    wave = float(rng.uniform(40, 200))
    return with_device(
        n,
        lambda c: Channel(
            c.data + (wave * np.sin(2 * np.pi * 50 * np.arange(len(c.data)) / c.rate)).astype(np.float32),
            c.rate,
            c.unit,
            c.limits,
        ),
        only=name,
    ).copy(map=n.map, cross=n.cross)


@fault("typing error in the list of people", "P1")
def _(n, rng, other):
    return n.copy(person={**n.person, **[{"age": "224"}, {"age": ""}, {"sex": "W"}, {"age": "1987"}][rng.integers(4)]})
