"""Saves aligned recordings in the Onda format (Apache Arrow tables plus plain sample files).

The format is defined at https://github.com/beacon-biosignals/Onda.jl (onda.signal@2 and onda.annotation@1).
On GitHub, .github/workflows/onda.yml reads a data set written here with the original Julia package.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import numpy as np
import pyarrow as pa

from .edf import Channel

SPACE = uuid.UUID("6f0b1c0e-7a52-4c39-9d3e-2f1f5f0a7c11")  # names of nights -> stable identifiers
NOTHING = -32768  # sample value where the device recorded nothing; such stretches also have an annotation "no data"


class _UUID(pa.ExtensionType):
    """How Arrow.jl marks identifiers, so that they are real UUIDs in Julia."""

    def __init__(self):
        super().__init__(pa.binary(16), "JuliaLang.UUID")

    def __arrow_ext_serialize__(self) -> bytes:
        return b""

    @classmethod
    def __arrow_ext_deserialize__(cls, storage, serialized):
        return cls()


SPAN = pa.struct([pa.field("start", pa.duration("ns"), False), pa.field("stop", pa.duration("ns"), False)])
SIGNAL = [
    ("sensor_type", pa.string()),
    ("channels", pa.list_(pa.field("item", pa.string(), False))),
    ("sample_unit", pa.string()),
    ("sample_resolution_in_unit", pa.float64()),
    ("sample_offset_in_unit", pa.float64()),
    ("sample_type", pa.string()),
    ("sample_rate", pa.float64()),
    ("file_path", pa.string()),
    ("file_format", pa.string()),
    ("sensor_label", pa.string()),
]


def snake(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def night_id(name: str) -> uuid.UUID:
    return uuid.uuid5(SPACE, name)


def stored(identifier: uuid.UUID) -> bytes:
    """Arrow.jl keeps the 16 bytes of an identifier in the order of the processor, not in the written order."""
    return identifier.int.to_bytes(16, "little")


def store(folder: Path, night: str, label: str, kind: str, channels: dict[str, Channel], step: float = 0.1) -> dict:
    """Writes the samples of one device (all channels with the same rate and length) -> row for the table of signals."""
    parts = list(channels.values())
    n = min(len(c.data) for c in parts)
    x = np.stack([c.data[:n] for c in parts], 1)
    steps = np.clip(np.round(np.nan_to_num(x) / step), NOTHING + 1, 32767)
    whole = np.where(np.isfinite(x), steps, NOTHING).astype("<i2")
    path = Path("samples") / snake(night) / f"{snake(label)}.lpcm.zst"
    (folder / path).parent.mkdir(parents=True, exist_ok=True)
    (folder / path).write_bytes(pa.compress(whole.tobytes(), codec="zstd", asbytes=True))
    return {
        "recording": stored(night_id(night)),
        "span": {"start": 0, "stop": round(n / parts[0].rate * 1e9)},
        "sensor_type": snake(kind),
        "sensor_label": snake(label),
        "channels": [snake(c) for c in channels],
        "sample_unit": "microvolt",
        "sample_resolution_in_unit": step,
        "sample_offset_in_unit": 0.0,
        "sample_type": "int16",
        "sample_rate": float(parts[0].rate),
        "file_path": path.as_posix(),
        "file_format": "lpcm.zst",
    }


def note(night: str, start: float, stop: float, kind: str, value: str) -> dict:
    """One annotation: something that is true for a stretch of a night."""
    return {
        "recording": stored(night_id(night)),
        "id": stored(uuid.uuid5(night_id(night), f"{kind} {value} {start:.3f} {stop:.3f}")),
        "span": {"start": round(start * 1e9), "stop": round(stop * 1e9)},
        "kind": kind,
        "value": value,
    }


def _table(rows: list[dict], columns: list[tuple[str, pa.DataType]], ids: list[str], schema: str) -> pa.Table:
    fields = (
        [pa.field(c, _UUID(), False) for c in ids]
        + [pa.field("span", SPAN, False)]
        + [pa.field(c, t, False) for c, t in columns]
    )
    arrays = [pa.ExtensionArray.from_storage(_UUID(), pa.array([r[c] for r in rows], pa.binary(16))) for c in ids]
    arrays += [pa.array([r["span"] for r in rows], SPAN)] + [pa.array([r[c] for r in rows], t) for c, t in columns]
    return pa.Table.from_arrays(arrays, schema=pa.schema(fields, {"legolas_schema_qualified": schema}))


def write_tables(folder: Path, signals: list[dict], notes: list[dict]) -> None:
    for name, table in (
        ("signals", _table(signals, SIGNAL, ["recording"], "onda.signal@2")),
        (
            "annotations",
            _table(notes, [("kind", pa.string()), ("value", pa.string())], ["recording", "id"], "onda.annotation@1"),
        ),
    ):
        with pa.OSFile(str(folder / f"onda.{name}.arrow"), "wb") as f, pa.ipc.new_file(f, table.schema) as w:
            w.write_table(table)


def load(folder: Path, night: str, label: str) -> dict[str, Channel]:
    """Reads one device of one night back."""
    with pa.memory_map(str(folder / "onda.signals.arrow")) as f:
        rows = pa.ipc.open_file(f).read_all()
    ids = [v.as_py() if not hasattr(v, "value") else v.value.as_py() for v in rows["recording"]]
    row = next(
        {c: rows[c][i].as_py() for c in rows.column_names if c != "recording"}
        for i, r in enumerate(ids)
        if r == stored(night_id(night)) and rows["sensor_label"][i].as_py() == snake(label)
    )
    span = [
        int(v / np.timedelta64(1, "ns")) if isinstance(v, np.timedelta64) else round(v.total_seconds() * 1e9)
        for v in (row["span"]["start"], row["span"]["stop"])
    ]
    k = len(row["channels"])
    n = round((span[1] - span[0]) / 1e9 * row["sample_rate"])
    raw = pa.decompress(
        (folder / row["file_path"]).read_bytes(), decompressed_size=n * k * 2, codec="zstd", asbytes=True
    )
    x = np.frombuffer(raw, "<i2").reshape(n, k)
    return {
        c: Channel(
            np.where(x[:, i] == NOTHING, np.nan, x[:, i] * row["sample_resolution_in_unit"]).astype(np.float32),
            row["sample_rate"],
        )
        for i, c in enumerate(row["channels"])
    }
