"""Simpler ways to line up two recordings, for comparison. Both get the rough start offset as a gift."""

from __future__ import annotations

import numpy as np
from scipy import signal

from .clock import Alignment, Channel, Long, Piece


def windows(
    pairs: list[tuple[Channel, Channel]], rough: float, band=(0.5, 15.0), long=300.0, step=60.0, reach=60.0
) -> np.ndarray:
    """Shift and similarity of long windows in the middle 80 % of the night
    -> rows: device time (start), shift, similarity.
    """
    out = []
    for ref, dev in pairs:
        rate = dev.rate
        sos = signal.butter(4, band, "bandpass", fs=rate, output="sos")
        x, y = (signal.sosfiltfilt(sos, np.nan_to_num(c.data)).astype(np.float32) for c in (ref, dev))
        m, r = int(long * rate), int(reach * rate)
        usable = min(len(x), len(y))
        rows = []
        for s in range(int(0.1 * usable), min(int(0.9 * usable), len(y) - m) + 1, int(step * rate)):
            a = s + int(rough * rate) - r
            low, high = max(a, 0), min(a + m + 2 * r, len(x))
            if high - low < m + 1:
                continue
            c = np.abs(Long(x[None, low:high], m).similarity(y[None, s : s + m]))[0]
            k = int(c.argmax())
            rows.append((s / rate, (low + k - s) / rate, c[k]))
        out.append(np.array(rows).reshape(-1, 3))
    n = min(len(o) for o in out)
    return np.median(np.stack([o[:n] for o in out]), 0)


def one_line(pairs: list[tuple[Channel, Channel]], rough: float = 0.0) -> Alignment:
    """The method of Luna's INSERT command with its default settings: one straight line through windows of 5 minutes.

    Written again from its source (remnrem/luna-base, edf/insert.cpp, commit ac419d9). The signals are compared from 0.5
    to 15 Hz. Windows with a similarity below 0.3 are left out, then windows further than 3 standard deviations from the
    line, two times. As in the original, the time of a window is its start. This adds a constant (half a window times
    the drift), so the study compares all methods without their constant.
    """
    t, y, r = windows(pairs, rough).T
    keep = r >= 0.3
    if keep.sum() < 3:
        return Alignment(False)
    for _ in range(2):
        line = np.polyfit(t[keep], y[keep], 1)
        off = np.abs(y - np.polyval(line, t))
        keep &= off <= 3 * np.sqrt(np.sum(off[keep] ** 2) / (keep.sum() - 2))
    line = np.polyfit(t[keep], y[keep], 1)
    return Alignment(True, [Piece(0.0, len(pairs[0][1].data) / pairs[0][1].rate, float(line[1]), float(line[0]))])


def one_shift(pairs: list[tuple[Channel, Channel]], rough: float = 0.0) -> Alignment:
    """The best single shift for the whole night: no drift, no jumps."""
    t, y, r = windows(pairs, rough, band=(8.0, 30.0), long=30.0, step=60.0, reach=60.0).T
    if (r >= 0.3).sum() < 3:
        return Alignment(False)
    return Alignment(True, [Piece(0.0, len(pairs[0][1].data) / pairs[0][1].rate, float(np.median(y[r >= 0.3])), 0.0)])
