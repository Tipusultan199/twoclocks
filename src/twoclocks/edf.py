"""Reading and writing EDF files (European Data Format), the common format of sleep and EEG recordings."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

MICROVOLT = {"uV": 1.0, "µV": 1.0, "\u03bcV": 1.0, "mV": 1e3, "V": 1e6, "nV": 1e-3}


@dataclass
class Channel:
    data: np.ndarray  # one number per sample, in ``unit``
    rate: float  # samples per second, as the file says
    unit: str = "uV"
    limits: tuple[float, float] = (-np.inf, np.inf)  # smallest and largest value that the device can store


@dataclass
class Recording:
    """Some channels of one device, all from the same start."""

    channels: dict[str, Channel]
    start: datetime | None = None
    notes: list[tuple[float, float, str]] = field(default_factory=list)  # start (s), length (s), text

    @property
    def seconds(self) -> float:
        return max((len(c.data) / c.rate for c in self.channels.values()), default=0.0)


class Header:
    """What an EDF file says about itself. Raises ValueError if the file is not EDF or was cut off inside the header."""

    def __init__(self, raw: bytes, size: int):
        if len(raw) < 256 or not raw[252:256].strip().isdigit():
            raise ValueError("this is not an EDF file")
        n = int(raw[252:256])
        if len(raw) < 256 * (n + 1):
            raise ValueError("the file ends inside its header")
        table = raw[256 : 256 * (n + 1)]

        def column(start: int, width: int) -> list[str]:
            return [
                table[start * n + i * width : start * n + (i + 1) * width].decode("latin-1").strip() for i in range(n)
            ]

        def numbers(start: int, width: int = 8) -> np.ndarray:
            return np.array([float(v or 0) for v in column(start, width)])

        self.labels, self.units, self.filters = column(0, 16), column(96, 8), column(136, 80)
        self.low, self.high, dlow, dhigh = (numbers(s) for s in (104, 112, 120, 128))
        self.samples = numbers(216).astype(int)  # per block
        self.block = float(raw[244:252])  # seconds
        self.said = int(raw[236:244])  # number of blocks according to the header
        self.first = 256 * (n + 1)
        self.whole = (size - self.first) // (2 * int(self.samples.sum()))  # number of blocks that are really there
        self.blocks = min(self.said, self.whole) if self.said > 0 else self.whole
        with np.errstate(divide="ignore", invalid="ignore"):
            self.gain = np.where(dhigh > dlow, (self.high - self.low) / (dhigh - dlow), 1.0)
        self.offset = self.low - self.gain * dlow
        self.at = np.concatenate([[0], np.cumsum(self.samples)])
        try:
            self.start = datetime.strptime(raw[168:184].decode("latin-1"), "%d.%m.%y%H.%M.%S")
        except ValueError:
            self.start = None

    @property
    def seconds(self) -> float:
        return self.blocks * self.block

    def rate(self, label: str) -> float:
        return self.samples[self.labels.index(label)] / self.block


def header(path: str | Path) -> Header:
    path = Path(path)
    with path.open("rb") as f:
        raw = f.read(256)
        if raw[252:256].strip().isdigit():
            raw += f.read(256 * int(raw[252:256]))
    return Header(raw, path.stat().st_size)


def read(path: str | Path, only: list[str] | None = None) -> Recording:
    """All channels of a file, or ``only`` some. Voltages are given in microvolts."""
    raw = Path(path).read_bytes()
    h = Header(raw, len(raw))
    blocks = np.frombuffer(raw, "<i2", h.blocks * h.at[-1], h.first).reshape(h.blocks, -1)
    out, notes = {}, []
    for i, label in enumerate(h.labels):
        part = blocks[:, h.at[i] : h.at[i + 1]]
        if label == "EDF Annotations":
            text = part.tobytes().decode("utf-8", "replace")
            for start, long, words in re.findall(
                r"([+-]\d+(?:\.\d*)?)(?:\x15(\d+(?:\.\d*)?))?\x14([^\x00]*)\x14\x00", text
            ):
                notes += [(float(start), float(long or 0), w) for w in words.split("\x14") if w]
        elif only is None or label in only:
            k = MICROVOLT.get(h.units[i], 1.0)
            data = ((part.reshape(-1) * h.gain[i] + h.offset[i]) * k).astype(np.float32)
            unit = "uV" if h.units[i] in MICROVOLT else h.units[i]
            out[label] = Channel(data, h.samples[i] / h.block, unit, (h.low[i] * k, h.high[i] * k))
    return Recording(out, h.start, notes)


def write(path: str | Path, rec: Recording, block: float = 1.0) -> None:
    """Saves a recording as EDF. Values that are missing (NaN) are stored as zero."""
    names = list(rec.channels)
    size = [round(c.rate * block) for c in rec.channels.values()]
    if any(abs(n - c.rate * block) > 1e-6 for n, c in zip(size, rec.channels.values())):
        raise ValueError("every channel needs a whole number of samples per block")
    blocks = min(len(c.data) // n for n, c in zip(size, rec.channels.values()))
    low, high, parts = [], [], []
    for n, c in zip(size, rec.channels.values()):
        x = np.nan_to_num(np.asarray(c.data[: blocks * n], float))
        a, b = c.limits if np.isfinite(c.limits).all() else (min(x.min(), -1.0), max(x.max(), 1.0))
        a, b = float(f"{a:.6g}"[:8]), float(f"{b:.6g}"[:8])  # what fits into the eight characters of the header
        low.append(a)
        high.append(b)
        parts.append(
            np.clip(np.round((x - a) / (b - a) * 65535 - 32768), -32768, 32767).astype("<i2").reshape(blocks, n)
        )

    def put(width: int, *values) -> str:
        return "".join(str(v)[:width].ljust(width) for v in values)

    n, channels = len(names), rec.channels.values()
    start = (rec.start or datetime(1985, 1, 1)).strftime("%d.%m.%y%H.%M.%S")
    head = (
        put(8, 0)
        + put(80, "X X X X", "Startdate X X X X")
        + start
        + put(8, 256 * (n + 1))
        + put(44, "")
        + put(8, blocks, f"{block:g}")
        + put(4, n)
    )
    head += (
        put(16, *names)
        + put(80 * n, "")
        + put(8, *(c.unit for c in channels), *low, *high, *[-32768] * n, *[32767] * n)
    )
    head += put(80 * n, "") + put(8, *size) + put(32 * n, "")
    raw = head.encode("latin-1", "replace")
    assert len(raw) == 256 * (n + 1)
    Path(path).write_bytes(raw + np.concatenate(parts, 1).tobytes())
