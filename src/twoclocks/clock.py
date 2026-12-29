"""How do the clocks of two devices differ? Found from the signals themselves, because both devices saw the same body.

1. Anchors: short pieces of one recording are searched in the whole other recording. This works without any time stamp.
2. Windows: every half minute is compared again near its anchors, to a fraction of a sample.
3. Pieces: the clock curve is described with as few straight lines as possible. Where two do not meet, the clock jumped.

Only fast rhythms are compared (8 to 30 Hz). Slow waves pass the input filters of different devices with different
delays, so they seem to move the clock when a person falls into deep sleep.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
from scipy import fft, ndimage, signal

from .edf import Channel

RATE = 128  # samples per second for all comparisons
BAND = (8.0, 30.0)  # Hz
WINDOW, STEP = 30.0, 15.0  # seconds
REACH = 1.5  # seconds: how far around the anchors a window is searched
WORST = 600e-6  # a clock may be wrong by 600 ppm (Bluetooth allows 500 ppm for the clock of a sleeping device)
# true rate / rate in the file: 250 for 256, 1000 for 1024, 200 for 256, ...
RATIOS = (1.0, 125 / 128, 128 / 125, 25 / 32, 32 / 25, 0.5, 2.0)
ENOUGH = 4  # so many anchors must agree before two recordings are called the same night
# seconds: brain waves travel across the head, so the lag of two electrodes changes a little with the sleep stage
WANDER = 0.003
# seconds: the smallest jump that is reported; the smallest if a device was silent at that moment
JUMP, SMALL_JUMP = 0.010, 0.005
PRICE = 100.0  # what one more line must save in squared errors, see fewest_lines


@dataclass
class Piece:
    """A stretch in which the clock runs straight.

    Reference time = device time + shift + drift * (device time - start).
    """

    start: float  # device seconds
    stop: float
    shift: float  # seconds, at the start
    drift: float  # seconds per second; 1e-6 is one part per million (ppm)

    def __call__(self, t):
        return t + self.shift + self.drift * (t - self.start)


@dataclass
class Jump:
    at: float  # device seconds; from here on the new piece holds
    size: float  # seconds: shift after minus shift before
    silent: float = 0.0  # seconds without any signal at this place
    who: str = ""  # which recording was silent: reference, device, or nobody


@dataclass
class Alignment:
    """What to add to the device's clock to get the time of the reference."""

    same: bool  # do both recordings show the same body at the same time?
    pieces: list[Piece] = field(default_factory=list)
    jumps: list[Jump] = field(default_factory=list)
    ratio: float = 1.0  # true sampling rate / rate in the file
    noise: float = np.nan  # seconds: scatter of single windows around the lines
    anchors: tuple[int, int] = (0, 0)  # agreeing, searched
    signs: tuple[int, ...] = ()  # for every pair of channels: -1 if one of them is upside down
    # windows: device time (middle), shift, similarity, used (1) or not (0)
    curve: np.ndarray = field(default_factory=lambda: np.empty((0, 4)))

    def to_reference(self, t) -> np.ndarray:
        """Device seconds -> seconds of the reference."""
        t = np.asarray(t, float)
        k = np.clip(np.searchsorted([p.start for p in self.pieces], t, "right") - 1, 0, None)
        shift, drift, start = (np.array([getattr(p, a) for p in self.pieces])[k] for a in ("shift", "drift", "start"))
        return t + shift + drift * (t - start)

    def to_device(self, t) -> np.ndarray:
        """Seconds of the reference -> device seconds. NaN where the device has nothing for this moment."""
        t = np.asarray(t, float)
        out = np.full(t.shape, np.nan)
        for i, p in enumerate(self.pieces):
            d = p.start + (t - p.start - p.shift) / (1 + p.drift)
            inside = (d >= (-np.inf if i == 0 else p.start)) & (d < (np.inf if i == len(self.pieces) - 1 else p.stop))
            out[inside] = d[inside]
        return out


def runs(flags: np.ndarray, least: int) -> np.ndarray:
    """Stretches of at least ``least`` true values -> rows: first index, index after the last."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(flags, np.int8), [0]]))).reshape(-1, 2)
    return edges[edges[:, 1] - edges[:, 0] >= least]


def prepare(c: Channel, ratio: float = 1.0) -> np.ndarray:
    """The part of a channel that is compared: 8 to 30 Hz, 128 samples per second.

    Silent stretches (2 s without any change) become exactly 0.
    """
    rate = c.rate * ratio
    raw = np.asarray(c.data, np.float32)
    silent = runs(np.append(np.diff(raw) == 0, False) | ~np.isfinite(raw), int(2 * rate)) / rate
    q = Fraction(RATE / rate).limit_denominator(4096)
    x = signal.resample_poly(np.nan_to_num(raw) - np.nanmedian(raw), q.numerator, q.denominator)
    x = signal.sosfiltfilt(signal.butter(3, BAND, "bandpass", fs=RATE, output="sos"), x)
    for a, b in np.round(silent * RATE).astype(int):
        x[max(0, a - RATE // 4) : b + RATE // 4] = 0
    usual = np.median(np.abs(x[x != 0])) if (x != 0).any() else 1.0
    return np.clip(x / usual, -8, 8).astype(np.float32)


class Long:
    """Long pieces of a recording (rows of samples), ready to be compared with many short ones."""

    def __init__(self, rows: np.ndarray, short: int):
        self.places, self.size = rows.shape[-1] - short + 1, fft.next_fast_len(rows.shape[-1], real=True)
        self.spectrum = fft.rfft(rows, self.size)
        total = np.cumsum(np.pad(np.square(rows, dtype=float), [(0, 0)] * (rows.ndim - 1) + [(1, 0)]), -1)
        energy = total[..., short:] - total[..., :-short]
        self.scale = np.where(energy > 1e-3 * short, 1 / np.sqrt(np.maximum(energy, 1e-9)), 0).astype(np.float32)

    def similarity(self, short: np.ndarray) -> np.ndarray:
        """Correlation (-1 to 1) of the short pieces with every place in the long ones."""
        c = fft.irfft(self.spectrum * np.conj(fft.rfft(short, self.size)), self.size)[..., : self.places]
        return c * self.scale / np.maximum(np.sqrt(np.square(short).sum(-1, keepdims=True)), 1e-6)


def find_anchors(pairs: list[tuple[np.ndarray, np.ndarray]], many: int) -> np.ndarray:
    """Short pieces of the device, each searched in the whole reference -> rows: device time (start), shift, similarity.

    The pairs of channels take turns, so one bad channel does not spoil the search. Every second sample is enough here.
    """
    rate = RATE // 2
    m, size = int(WINDOW * rate), 1 << 14
    hop = size - m + 1
    out = []
    for i, (ref, dev) in enumerate(pairs):
        ref, dev = ref[::2], dev[::2]
        count = np.cumsum(np.append(0, dev != 0))
        starts = np.flatnonzero((count[m:] - count[:-m])[:: m // 10] > 0.9 * m) * (m // 10)
        if len(ref) < m or len(starts) == 0:
            continue
        starts = np.unique(starts[np.linspace(0, len(starts) - 1, many + 2)[1:-1].astype(int)])[i :: len(pairs)]
        ref = np.pad(ref, (0, -(len(ref) - m + 1) % hop))
        rows = [ref[j : j + size] for j in range(0, len(ref) - m + 1, hop)]
        best = np.zeros((len(starts), 2))
        for j in range(0, len(rows), 8):  # small portions stay in the fast memory of the processor
            part = Long(np.stack(rows[j : j + 8]), m)
            for k, s in enumerate(starts):
                c = part.similarity(dev[None, s : s + m]).ravel()
                at = int(np.abs(c).argmax())
                if abs(c[at]) > abs(best[k, 1]):
                    best[k] = j * hop + at, c[at]
        out += [(s / rate, (at - s) / rate, r) for s, (at, r) in zip(starts, best, strict=True)]
    return np.array(sorted(out)).reshape(-1, 3)


def agreeing(a: np.ndarray) -> np.ndarray:
    """Anchors that at least three others confirm: the same shift, up to small jumps and the worst allowed clock.

    Pieces of a wrong recording fit best at random places of the night, so four of them hardly ever agree.
    """
    if len(a) == 0:
        return np.zeros(0, bool)
    near = np.abs(a[:, None, 1] - a[None, :, 1]) <= 0.5 + WORST * np.abs(a[:, None, 0] - a[None, :, 0])
    return near.sum(1) >= ENOUGH


def top(c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Place (with fraction) and height of the highest value of every row.

    Near its top a correlation looks like a cosine.
    """
    k = np.clip(c.argmax(-1), 1, c.shape[-1] - 2)
    p, q, r = (np.take_along_axis(c, k[:, None] + d, -1)[:, 0].astype(float) for d in (-1, 0, 1))
    angle = np.arccos(np.clip((p + r) / (2 * np.maximum(q, 1e-9)), -0.999, 0.999999))
    part = np.arctan((r - p) / (2 * np.maximum(q, 1e-9) * np.sin(angle))) / angle
    return k + np.clip(part, -0.5, 0.5), q


def compare(pairs: list[tuple[np.ndarray, np.ndarray]], anchors: np.ndarray) -> tuple[np.ndarray, tuple[int, ...]]:
    """Every half minute again, near the anchors before and after it
    -> rows: device time (middle), shift, similarity; signs of the pairs.
    """
    m, reach, step = int(WINDOW * RATE), int(REACH * RATE), int(STEP * RATE)
    length = min(len(d) for _, d in pairs)
    starts = np.arange(0, length - m + 1, step)
    after = np.clip(np.searchsorted(anchors[:, 0] * RATE, starts), 0, len(anchors) - 1)
    best = np.zeros((len(starts), 3))
    best[:, 0] = starts / RATE + WINDOW / 2
    signs = np.ones(len(pairs))
    for near in (np.maximum(after - 1, 0), after):
        shift = np.round(anchors[near, 1] * RATE).astype(int)
        for part in np.array_split(np.arange(len(starts)), max(1, len(starts) // 200)):
            total, weight, votes = 0.0, 1e-9, []
            for ref, dev in pairs:
                at = starts[part, None] + shift[part, None] - reach + np.arange(m + 2 * reach)
                long = np.where((at >= 0) & (at < len(ref)), ref[np.clip(at, 0, len(ref) - 1)], 0)
                short = dev[starts[part, None] + np.arange(m)]
                c = Long(long, m).similarity(short)
                high, low = c.max(-1), -c.min(-1)
                votes.append(np.sum(high**3 - low**3))
                r = np.clip(np.maximum(high, low), 0, 0.99)[:, None]
                w = r**2 / (1 - r**2) * (np.mean(short != 0, -1, keepdims=True) > 0.5)
                total, weight = total + w * c * np.sign(votes[-1] or 1), weight + w
            place, height = top(total / weight)
            # fits better upside down: not the same source at this moment
            height = np.where(-(total / weight).min(-1) > height, 0, height)
            better = height > best[part, 2]
            best[part[better], 1] = (shift[part] - reach + place)[better] / RATE
            best[part[better], 2] = height[better]
            signs += np.array(votes)
    return best, tuple(int(s) for s in np.where(signs < 0, -1, 1))


def fewest_lines(t: np.ndarray, y: np.ndarray, w: np.ndarray, price: float, least: int = 4) -> list[int]:
    """Split points into straight lines so that weighted squared errors + ``price`` per line are smallest
    -> first index of every line.
    """
    t = t - t.mean()
    s = np.concatenate([np.zeros((6, 1)), np.cumsum([w, w * t, w * y, w * t * t, w * t * y, w * y * y], 1)], 1)
    n = len(t)
    best, back = np.full(n + 1, np.inf), np.zeros(n + 1, int)
    best[0] = 0
    for j in range(least, n + 1):
        i = np.arange(0, j - least + 1)
        sw, st, sy, stt, sty, syy = s[:, j : j + 1] - s[:, i]
        spread = np.maximum(stt - st * st / sw, 1e-12)
        error = np.maximum(syy - sy * sy / sw - (sty - st * sy / sw) ** 2 / spread, 0)
        total = best[i] + error + price
        back[j] = i[total.argmin()]
        best[j] = total.min()
    cuts, j = [], n
    while j > 0:
        j = back[j]
        cuts.append(int(j))
    return cuts[::-1]


def reliable(t: np.ndarray, y: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Windows that are similar enough and agree with their neighbours. The others found a wrong peak."""
    ok = r > max(0.3, 0.6 * np.median(r[r > 0.3])) if (r > 0.3).any() else np.zeros(len(r), bool)
    for _ in range(2):
        if ok.sum() < 10:
            break
        flat = y[ok] - t[ok] * np.median(np.diff(y[ok]) / np.diff(t[ok]))  # without the drift
        near = np.array([np.median(flat[max(0, k - 5) : k + 6]) for k in range(len(flat))])
        off = np.abs(flat - near)
        ok[np.flatnonzero(ok)[off > max(0.005, 6 * 1.48 * np.median(off))]] = False
    return ok


def model(t: np.ndarray, steps: list[float], bends: list[float]) -> np.ndarray:
    """Columns of the clock curve: a constant, the drift, a step at every jump, a bend where the drift changes."""
    columns = [np.ones_like(t), t, *(t >= s for s in steps), *(np.maximum(0, t - b) for b in bends)]
    return np.stack(columns, 1).astype(float)


def silence(pairs, side: int) -> np.ndarray:
    """Stretches of 2 s and more in which no channel of one side (0 reference, 1 device) has a signal
    -> rows: start, stop in seconds.
    """
    length = min(len(p[side]) for p in pairs)
    return runs(np.all([p[side][:length] == 0 for p in pairs], 0), 2 * RATE) / RATE


def locate(pairs, signs, before, after, low: float, high: float) -> tuple[float, float, str]:
    """Where between two moments (device seconds) did the clock jump?

    ``before`` and ``after`` give the shift at a time -> time, silent seconds, who.
    """
    middle = (low + high) / 2
    found = [
        (b - a, b - after(middle), "reference")
        for a, b in silence(pairs, 0)
        if b - after(middle) > low and a - before(middle) < high
    ]
    found += [(b - a, b, "device") for a, b in silence(pairs, 1) if b > low and a < high]
    if found:
        long, at, who = max(found)
        return float(at), float(long), who
    # nobody was silent: before the jump the old line fits better, after it the new one
    t = np.arange(max(0, int(low * RATE)), min(min(len(d) for _, d in pairs), int(high * RATE))) / RATE
    gain = np.zeros(len(t))
    for (ref, dev), sign in zip(pairs, signs, strict=True):
        d = dev[round(t[0] * RATE) :][: len(t)]
        for line, way in ((before, 1), (after, -1)):
            r = ndimage.map_coordinates(ref, [(t + line(t)) * RATE], np.float32, order=3, cval=0.0)
            gain += sign * way * d * r / (1 + np.abs(d * r))
    return float(t[np.cumsum(gain).argmax()]), 0.0, "nobody"


def align(pairs: list[tuple[Channel, Channel]], ratios=RATIOS) -> Alignment:
    """The time map between a reference and a device.

    Every pair (reference channel, device channel) sees the same signal.
    """
    for ratio in ratios:
        ready = [(prepare(a), prepare(b, ratio)) for a, b in pairs]
        anchors = find_anchors(ready, 24)
        good = agreeing(anchors)
        if good.sum() >= ENOUGH:
            break
    else:
        return Alignment(False, anchors=(int(good.sum()), len(anchors)))
    anchors = find_anchors(ready, 96)
    good = agreeing(anchors)
    curve, signs = compare(ready, anchors[good])
    t, y, r = curve.T
    ok = reliable(t, y, r)
    t, y, r = t[ok], y[ok], np.clip(r[ok], 0, 0.99)
    w = r**2 / (1 - r**2)
    w = np.clip(w / np.median(w), 0.05, 4)
    bend = (y[2:-2] - (y[:-4] + y[4:]) / 2) * np.sqrt(w[2:-2] / 1.5)
    noise = float(1.48 * np.median(np.abs(bend)))
    cuts = [*fewest_lines(t, y - np.median(y), w / (noise**2 + WANDER**2), PRICE), len(t)]
    steps, bends, jumps = [], [], []
    for a, b, c in zip(cuts, cuts[1:], cuts[2:], strict=False):
        middle = (t[b - 1] + t[b]) / 2
        old, new = (
            np.polynomial.Polynomial(np.polynomial.polynomial.polyfit(t[i:j] - middle, y[i:j], 1, w=np.sqrt(w[i:j])))
            for i, j in ((a, b), (b, c))
        )
        at, long, who = locate(
            ready,
            signs,
            lambda u, line=old, m=middle: line(u - m),
            lambda u, line=new, m=middle: line(u - m),
            t[b - 1] - WINDOW,
            t[b] + WINDOW,
        )
        size, turn = abs(new(0) - old(0)), abs(new.deriv()(0) - old.deriv()(0))
        if size >= (SMALL_JUMP if long else JUMP):
            steps.append(at)
            jumps.append(Jump(at, 0.0, long, who))
            if turn * min(t[b - 1] - t[a], t[c - 1] - t[b]) > 2 * WANDER:
                bends.append(at)
        else:
            bends.append(middle)
    x = model(t, steps, bends)
    coef = np.linalg.lstsq(x * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
    end = len(pairs[0][1].data) / pairs[0][1].rate / ratio
    edges = [0.0, *sorted({*steps, *bends}), end]
    pieces = []
    for a, b in zip(edges, edges[1:], strict=False):
        middle = np.array([a, (a + b) / 2])
        now = coef[0] + coef[1] * middle + sum(c * (middle[1] >= s) for c, s in zip(coef[2:], steps, strict=False))
        now = now + sum(c * np.maximum(0, middle - k) for c, k in zip(coef[2 + len(steps) :], bends, strict=True))
        pieces.append(Piece(a, b, float(now[0]), float((now[1] - now[0]) / (middle[1] - a))))
    for j, size in zip(jumps, coef[2:], strict=False):
        j.size = float(size)
    return Alignment(
        True, pieces, jumps, ratio, noise, (int(good.sum()), len(anchors)), signs, np.column_stack([curve, ok])
    )


def sample(c: Channel, t: np.ndarray, ratio: float = 1.0) -> np.ndarray:
    """Values of a channel at any moments (seconds), also between its samples. NaN outside and in holes."""
    x = np.asarray(c.data, np.float32)
    hole = ~np.isfinite(x)
    place = np.nan_to_num(np.asarray(t, float) * c.rate * ratio, nan=-9.0)
    out = ndimage.map_coordinates(np.where(hole, 0, x), [place], np.float32, order=3, mode="nearest")
    out[(place < 0) | (place > len(x) - 1)] = np.nan
    if hole.any():
        near = np.clip(np.round(place).astype(int), 0, len(x) - 1)
        out[hole[near]] = np.nan
    return out


def repair(c: Channel, a: Alignment, seconds: float, rate: float | None = None) -> Channel:
    """The device's channel on the clock of the reference: same start, same length. NaN where the device has nothing."""
    rate = rate or c.rate
    if rate < c.rate * a.ratio:  # fewer samples than before: remove what they cannot carry
        low = signal.butter(6, 0.45 * rate, "lowpass", fs=c.rate * a.ratio, output="sos")
        hole = ~np.isfinite(c.data)
        c = Channel(
            np.where(hole, np.nan, signal.sosfiltfilt(low, np.where(hole, 0, c.data))), c.rate, c.unit, c.limits
        )
    t = np.arange(round(seconds * rate)) / rate
    return Channel(sample(c, a.to_device(t), a.ratio), rate, c.unit, c.limits)


def in_words(a: Alignment) -> str:
    """The result for people."""
    if not a.same:
        return (
            f"Not the same recording: only {a.anchors[0]} of {a.anchors[1]} pieces of the device were found at matching"
            f" places of the reference ({ENOUGH} are needed)."
        )
    first, end = a.pieces[0], a.pieces[-1].stop
    lines = [
        f"Same recording: {a.anchors[0]} of {a.anchors[1]} pieces of the device were found at matching places of the"
        " reference."
    ]
    lines.append(
        f"The device started {abs(first.shift):.3f} s {'after' if first.shift > 0 else 'before'} the reference."
    )
    if a.ratio != 1:
        lines.append(
            f"One of the two headers states a wrong sampling rate: the true rate is {a.ratio:.4f} times the stated one,"
            " relative to the other file."
        )
    drift = sum(p.drift * (p.stop - p.start) for p in a.pieces) / end
    lines.append(
        f"The device's clock runs {abs(drift) * 1e6:.1f} ppm {'slow' if drift > 0 else 'fast'}:"
        f" {abs(drift) * end * 1000:.0f} ms over the whole recording."
    )
    for j in a.jumps:
        why = f"the {j.who} was silent for {j.silent:.0f} s" if j.silent else "no trace in the files"
        lines.append(f"Jump at {j.at / 3600:.2f} h: {j.size * 1000:+.0f} ms ({why}).")
    share = a.curve[:, 3].mean() if len(a.curve) else 0
    lines.append(
        f"{share:.0%} of the recording could be compared; single half-minute windows scatter by"
        f" {a.noise * 1000:.1f} ms."
    )
    return "\n".join(lines)
