"""The public recordings of the study. None of them needs an account or a signed agreement."""

from __future__ import annotations

import io
import re
import tarfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .edf import Channel, header, read

BOAS = "https://s3.amazonaws.com/openneuro.org/ds005555/"  # 128 nights, sleep lab and headband (version 1.1.3, CC0)
# 13 people, ECG of four devices (CC BY 4.0)
FIVE = "https://physionet-open.s3.amazonaws.com/simultaneous-measurements/1.0.2/"
# five experts, 80 nights (MIT)
DREEM = (
    "https://codeload.github.com/Dreem-Organization/dreem-learning-evaluation/tar.gz/"
    "1e4c142d84634b60898845243b01b81d7eb4acec"
)
# DOD-H: epochs of lights off and on that the authors used (their README gives the numbers under other names; length and
# agreement of the files show which nights are meant)
LIGHTS = {
    "5bf0f969-304c-581e-949c-50c108f62846": (60, None),
    "b5d5785d-87ee-5078-b9b9-aac6abd4d8de": (60, None),
    "3e842aa8-bcd9-521e-93a2-72124233fe2c": (0, 620),
}
# device -> its ECG in the authors' file
DEVICES = {"NEXUS": "NEXUS/Sensor-B", "FAROS": "FAROS/ECG", "HX": "HEXOSKIN/ECG_I", "SOT": "SOT/EKG 3"}


def get(url: str, path: Path, tries: int = 6) -> Path:
    """Downloads one file, unless it is there already. A download that broke off is started again."""
    if path.exists() and path.stat().st_size:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    for attempt in range(tries):
        try:
            with (
                urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"}), timeout=120
                ) as r,
                part.open("wb") as f,
            ):
                while block := r.read(1 << 20):
                    f.write(block)
                size = int(r.headers.get("Content-Length") or f.tell())
            if part.stat().st_size != size:
                raise OSError(f"got {part.stat().st_size} of {size} bytes")
            part.replace(path)
            return path
        except OSError as problem:
            if attempt == tries - 1 or (isinstance(problem, urllib.error.HTTPError) and problem.code in (403, 404)):
                raise OSError(f"{url}: {problem}") from problem
            time.sleep(2**attempt)
    raise AssertionError


def get_nights(folder: Path, nights: list[str], connections: int = 8) -> None:
    """The four files of every night, in the folders of the data set, and the list of people."""
    get(BOAS + "participants.tsv", folder / "participants.tsv")
    names = [
        f"{n}/eeg/{n}_task-Sleep_acq-{a}"
        for n in nights
        for a in ("psg_eeg.edf", "psg_events.tsv", "headband_eeg.edf", "headband_events.tsv")
    ]
    with ThreadPoolExecutor(connections) as pool:
        list(pool.map(lambda n: get(BOAS + n, folder / n), names))


def all_nights(folder: Path) -> list[tuple[str, str]]:
    """(night, person) for all nights in the list of people."""
    rows = [
        line.split("\t")
        for line in get(BOAS + "participants.tsv", folder / "participants.tsv").read_text(encoding="utf-8").splitlines()
    ]
    at = rows[0].index("pid")
    return [(r[0], r[at]) for r in rows[1:] if r[0]]


def get_people(folder: Path, people: list[str], connections: int = 6) -> None:
    """Raw files of the four devices and the authors' synchronized file, for every person."""
    names = (
        [f"raw_data/{p}_{d}.edf" for p in people for d in DEVICES]
        + [f"generated_data/{p}.{e}" for p in people for e in ("hea", "dat")]
    )
    with ThreadPoolExecutor(connections) as pool:
        list(pool.map(lambda n: get(FIVE + n, folder / Path(n).name), names))


def raw_ecg(folder: Path, person: str, device: str) -> Channel:
    """The ECG as this device stored it."""
    path = folder / f"{person}_{device}.edf"
    label = next(c for c in header(path).labels if ("EKG" in c or "ECG" in c or "EEG" in c) and "HRV" not in c)
    return read(path, [label]).channels[label]


def aligned_ecg(folder: Path, person: str, device: str) -> Channel:
    """The same ECG in the authors' synchronized file (WFDB format 16, 256 samples per second for all devices)."""
    head = (folder / f"{person}.hea").read_text(encoding="latin-1").splitlines()
    n, rate = int(head[0].split()[1]), float(head[0].split()[2])
    lines = [line.split(maxsplit=8) for line in head[1 : n + 1]]
    at = next(i for i, x in enumerate(lines) if x[8].startswith(DEVICES[device]) and "filtered" not in x[8])
    values = np.fromfile(folder / f"{person}.dat", "<i2").reshape(-1, n)[:, at].astype(np.float32)
    values[values == -32768] = np.nan
    return Channel(values / float(re.match(r"[-\d.e+]+", lines[at][2]).group()) * 1000, rate)


def in_place(night: str, experts: np.ndarray, computer: np.ndarray) -> np.ndarray:
    """The program's stages next to those of the experts (-1 where it gave none).

    The program only got the part of the night that all experts have scored, so its file starts later than theirs
    (this is the rule in evaluation.py of the authors). A file that has another length is refused.
    """
    off, on = LIGHTS.get(night, (0, None))
    start = max(off, *(int(np.flatnonzero(y >= 0)[0]) for y in experts))
    stop = min(on or experts.shape[1], *(int(np.flatnonzero(y >= 0)[-1]) + 1 for y in experts))
    out = np.full(experts.shape[1], -1)
    if len(computer) == len(out):
        out[start:stop] = computer[start:stop]
    elif len(computer) == stop - start:
        out[start:stop] = computer
    else:
        raise ValueError(f"{night}: the program scored {len(computer)} epochs, the experts {stop - start}")
    return out


def dreem_scores(folder: Path, part: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Night -> stages of the five experts (rows) and of a computer program: SimpleSleepNet, trained on other nights."""
    import json

    pack = get(DREEM, folder / "dreem.tar.gz")
    found: dict[str, dict[str, np.ndarray]] = {}
    with tarfile.open(fileobj=io.BytesIO(pack.read_bytes())) as tar:
        for m in tar:
            hit = re.search(
                rf"/(scorers/{part}/scorer_(\d)|results/{part}/base_models/SimpleNet)/([^/]+)\.json$", m.name
            )
            if hit:
                found.setdefault(hit[3], {})[hit[2] or "computer"] = np.array(json.load(tar.extractfile(m)))
    out = {}
    for night, files in sorted(found.items()):
        experts = np.stack([files[str(k)] for k in range(1, 6)])
        out[night] = experts, in_place(night, experts, files["computer"])
    return out
