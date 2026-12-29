"""Is a channel usable? Every channel gets one word for every 30 seconds, from the signal of this device alone."""

from __future__ import annotations

import numpy as np
from scipy import signal

from .edf import Channel

EPOCH = 30  # seconds
# the first word that applies is used, "good" if none does
WORDS = ("good", "silent", "clipped", "too weak", "too strong", "mains hum", "noisy")
LIMITS = {
    "silent": 0.10,  # share of the epoch without any change of the signal
    "clipped": 0.01,  # share of the samples at the end of the device's range
    "too weak": 3.0,  # uV, usual size of the signal between 0.5 and 30 Hz
    "too strong": 200.0,  # uV
    "mains hum": 0.2,  # share of the power between 0.5 and 100 Hz that sits at 50 or 60 Hz
    # power between 15 and 45 Hz / power between 0.5 and 15 Hz; in an EEG the slow waves are always stronger
    "noisy": 1.0,
}


def features(c: Channel) -> np.ndarray:
    """One row for every epoch, one column for every limit above."""
    n = int(c.rate * EPOCH)
    x = np.asarray(c.data, np.float32)[: len(c.data) // n * n].reshape(-1, n)
    hole = ~np.isfinite(x)
    still = np.mean(np.diff(np.where(hole, 0, x), axis=1) == 0, 1)
    span = [(c.limits[0], 1), (c.limits[1], -1)]
    edge = np.mean(
        np.any(
            [way * (x - end) <= 1e-3 * (c.limits[1] - c.limits[0]) for end, way in span if np.isfinite(end)] or [hole],
            0,
        ),
        1,
    )
    mean = np.where(hole, 0, x).sum(1, keepdims=True) / np.maximum((~hole).sum(1, keepdims=True), 1)
    f, p = signal.welch(np.where(hole, 0, x - mean), c.rate, nperseg=int(4 * c.rate), axis=1)
    step = f[1] - f[0]

    def power(low: float, high: float) -> np.ndarray:
        return p[:, (f >= low) & (f < high)].sum(1) * step + 1e-12

    size = np.sqrt(power(0.5, 30))
    top = min(100.0, c.rate / 2)
    mains = [power(m - 1, m + 1) if m + 1 < c.rate / 2 else np.zeros(len(x)) for m in (50, 60)]
    hum = np.maximum(*mains) / power(0.5, top)
    return np.column_stack([still, edge, size, size, hum, power(15, 45) / power(0.5, 15)])


def judge(c: Channel, limits: dict | None = None) -> np.ndarray:
    """Number of the word (see WORDS) for every epoch of a channel."""
    limit = list({**LIMITS, **(limits or {})}.values())
    v = features(c)
    bad = np.column_stack([
        v[:, 0] > limit[0],
        v[:, 1] > limit[1],
        v[:, 2] < limit[2],
        v[:, 3] > limit[3],
        v[:, 4] > limit[4],
        v[:, 5] > limit[5],
    ])
    return np.where(bad.any(1), bad.argmax(1) + 1, 0)
