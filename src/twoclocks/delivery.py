"""One night arrives from a site: is it complete, is it what we agreed on, and what must the site do?

Every check is a small function with a number. Its first line of text is also its line in docs/TRANSFER_SPEC.md,
so the agreement that people read and the checks that run cannot drift apart.
"""

from __future__ import annotations

import csv
import difflib
import hashlib
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import yaml

from . import clock, edf, quality, scores

LEVELS = {
    "stop": "The night cannot be used before the site has corrected it.",
    "ask": "The night can be used in part, or after an answer of the site.",
    "fixed": "Corrected automatically; the correction is stored with the night.",
}


@dataclass
class Finding:
    check: str  # number, for example F1
    level: str  # stop, ask or fixed
    where: str
    what: str  # what we saw, in words that need no technical knowledge
    do: str = ""  # what the site should do


@dataclass
class Night:
    """Everything that belongs to one delivered night. ``read_night`` fills it, tests and experiments can change it."""

    name: str
    spec: dict
    # reference and device: header, or why it could not be read
    heads: dict[str, edf.Header | str] = field(default_factory=dict)
    patient: dict[str, str] = field(default_factory=dict)  # free text in the headers, where names could hide
    channels: dict[str, dict[str, edf.Channel]] = field(default_factory=dict)
    labels: dict[str, list[str]] = field(default_factory=dict)
    start: dict[str, object] = field(default_factory=dict)
    stages: list[str] | None = None  # as delivered
    person: dict[str, str] | None = None
    marks: dict[str, str] = field(default_factory=dict)  # file -> SHA-256
    known: dict[str, str] = field(default_factory=dict)  # fingerprints of earlier nights -> name
    # measured once by ``measure``, because several checks need them
    map: clock.Alignment | None = None
    words: dict[str, np.ndarray] = field(default_factory=dict)  # channel -> quality of every epoch, see quality.WORDS
    cross: float | None = None  # do the crossed pairs of channels fit better than the straight ones? (above 0: yes)
    inner: float | None = None  # the same inside the reference, with its neighbours on each side
    signs: np.ndarray | None = None  # what changes with the sleep stage, from the reference
    fit: tuple[int, float] | None = None  # where the scores fit best, and how clear that is

    @property
    def pairs(self) -> list[tuple[edf.Channel, edf.Channel]]:
        return [(self.channels["reference"][a], self.channels["device"][b]) for a, b in self.spec["pairs"]]

    def complete(self) -> bool:
        return all(
            a in self.channels.get("reference", {}) and b in self.channels.get("device", {})
            for a, b in self.spec["pairs"]
        )

    def copy(self, **changes) -> Night:
        """The same night with some parts replaced. What was measured on these parts is forgotten."""
        if "channels" in changes:
            changes = {"map": None, "cross": None, **changes}
            if changes["channels"].get("reference") is not self.channels.get("reference"):
                changes = {"signs": None, "fit": None, "inner": None, **changes}
        if "stages" in changes:
            changes = {"fit": None, **changes}
        return replace(self, **changes)


def load_spec(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def wanted(side: dict) -> list[str]:
    """All channels that the checks use, alternatives included."""
    return [c for entry in side["needed"] for c in ([entry] if isinstance(entry, str) else entry)]


def read_night(folder: str | Path, name: str, spec: dict) -> Night:
    """Reads the files of one night. Problems do not raise errors here: the checks report them."""
    night, folder = Night(name, spec), Path(folder)
    for side in ("reference", "device"):
        path = folder / spec["files"][side].format(night=name)
        try:
            head = edf.header(path)
            night.marks[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            night.patient[side] = path.open("rb").read(168)[8:168].decode("latin-1").strip()
            night.labels[side], night.start[side], night.heads[side] = head.labels, head.start, head
            night.channels[side] = edf.read(
                path, wanted(spec[side]) + ([b for _, b in spec.get("sides", [])] if side == "reference" else [])
            ).channels
        except FileNotFoundError:
            night.heads[side] = "the file is missing"
        except ValueError as problem:
            night.heads[side] = str(problem)
    path = folder / spec["files"]["scores"].format(night=name)
    if path.exists():
        with path.open(newline="", encoding="utf-8") as f:
            night.stages = [row.get(spec["scores"]["column"], "") for row in csv.DictReader(f, delimiter="\t")]
    path = folder / spec["files"]["people"]
    if path.exists():
        with path.open(newline="", encoding="utf-8") as f:
            night.person = next(
                (row for row in csv.DictReader(f, delimiter="\t") if row.get(spec["people"]["name"]) == name), None
            )
    return night


# ------------------------------------------------------------------ the checks

CHECKS: dict[str, tuple[str, str, Callable]] = {}  # number -> level, sentence, function


def check(number: str, level: str):
    def add(function):
        CHECKS[number] = level, function.__doc__.splitlines()[0], function
        return function

    return add


def clock_time(seconds: float) -> str:
    return f"{int(seconds // 3600)}:{int(seconds % 3600 // 60):02d} h"


@check("F1", "stop")
def whole_files(n: Night) -> Iterator[Finding]:
    """Both recordings are there and complete: the file is as long as its header says."""
    for side in ("reference", "device"):
        h = n.heads.get(side, "the file is missing")
        if isinstance(h, str):
            yield Finding("F1", "stop", side, f"The recording cannot be opened: {h}.", "Please send the file again.")
        elif h.whole < h.said:
            yield Finding(
                "F1",
                "stop",
                side,
                f"The file ends after {clock_time(h.whole * h.block)}, but it should be {clock_time(h.said * h.block)}"
                " long. The upload probably broke off.",
                "Please send the file again.",
            )


@check("F2", "stop")
def nobody_named(n: Night) -> Iterator[Finding]:
    """The file header holds no name and no birth date, only the code of the night."""
    known = {"x", "f", "m", "startdate", n.name.lower()}
    for side, text in n.patient.items():
        rest = [w for w in re.split(r"[\s_,;]+", text) if w and w.lower() not in known]
        if rest:  # the message must not repeat what was found
            yield Finding(
                "F2",
                "stop",
                side,
                "The header of the file contains text that could be a name or a birth date.",
                "Please remove it and send the file again. We do not keep this copy.",
            )


@check("F3", "stop")
def right_channels(n: Night) -> Iterator[Finding]:
    """All needed channels are there, with the agreed names."""
    for side, labels in n.labels.items():
        spec = n.spec[side]
        new = [c for c in labels if c not in wanted(spec) + spec["welcome"] and c != "EDF Annotations"]
        missing = [c for c in ([c] if isinstance(c, str) else c for c in spec["needed"]) if not set(c) & set(labels)]
        for names in missing:
            like = difflib.get_close_matches(names[0], new, 1, 0.3)
            yield Finding(
                "F3",
                "stop",
                " or ".join(names),
                f"The channel {' or '.join(names)} is missing." + (f" Is it the one called {like[0]}?" if like else ""),
                "Please use the agreed channel names, or tell us which channel it is.",
            )
        if new and not missing:
            yield Finding(
                "F3",
                "ask",
                side,
                f"There are channels that we do not know: {', '.join(new)}.",
                "Please tell us what they are.",
            )


@check("F4", "fixed")
def right_rate(n: Night) -> Iterator[Finding]:
    """The sampling rate is the agreed one, and it is also true: it was compared with the other device."""
    for side, parts in n.channels.items():
        rates = {round(c.rate, 2) for c in parts.values()}
        if rates and rates != {float(n.spec[side]["rate"])}:
            yield Finding(
                "F4",
                "ask",
                side,
                f"The file has {', '.join(f'{r:g}' for r in sorted(rates))} samples per second, agreed were"
                f" {n.spec[side]['rate']}.",
                "Please check the settings of the device.",
            )
    if n.map and n.map.same and n.map.ratio != 1:
        said = next(iter(n.channels["device"].values())).rate
        yield Finding(
            "F4",
            "fixed",
            "device",
            f"The header says {said:.0f} samples per second, but compared with the sleep lab the device recorded"
            f" {said * n.map.ratio:.0f}. We used the true rate.",
            "Please correct the export settings before the next night.",
        )


@check("F5", "ask")
def right_unit(n: Night) -> Iterator[Finding]:
    """The signals have the size of brain signals, so the unit in the header is right."""
    for parts in n.channels.values():
        sizes = {}
        for name in [c for pair in n.spec["pairs"] for c in pair if c in parts]:
            size = quality.features(parts[name])[:, 2]
            if (size > 1e-6).any():
                sizes[name] = float(np.median(size[size > 1e-6]))
        if any(1 < size < 1000 for size in sizes.values()):
            # a wrong unit changes all channels of a device; a single tiny signal is an electrode without contact (Q1)
            continue
        for name, size in sizes.items():
            factor = 1000 if 1 < size * 1000 < 1000 else 0.001 if 1 < size / 1000 < 1000 else None
            yield Finding(
                "F5",
                "ask",
                name,
                f"The signal is about {size:.3g} microvolts large. Brain signals have about 10 to 100."
                + (
                    f" It fits if all values are {'multiplied' if factor > 1 else 'divided'} by 1000." if factor else ""
                ),
                "Please check the unit in the export settings.",
            )


@check("F6", "stop")
def same_night(n: Night) -> Iterator[Finding]:
    """Both devices recorded the same person in the same night."""
    if n.map and not n.map.same:
        yield Finding(
            "F6",
            "stop",
            "both",
            "The two recordings do not show the same night: the headband's brain signals appear nowhere in the"
            " recording of the sleep lab.",
            "Please check whether files of two nights were mixed up.",
        )


def crossed(left: tuple, right: tuple, words: list[np.ndarray], m: clock.Alignment | None = None) -> float:
    """Similarity of the crossed channels minus similarity of the straight ones, where all of them have a good signal.

    ``left`` and ``right`` are pairs (channel, its neighbour); ``m`` is the time map if the neighbour belongs to another
    device.
    """
    x = np.stack([clock.prepare(p[0]) for p in (left, right)])
    y = np.stack([clock.prepare(p[1], m.ratio if m else 1.0) for p in (left, right)])
    out, long = [], quality.EPOCH * clock.RATE
    for s in range(0, y.shape[1] - long, 4 * long):
        i = np.arange(s, s + long)
        j = np.round(m.to_reference(i / clock.RATE) * clock.RATE).astype(int) if m else i
        if (
            j[0] < 0
            or j[-1] >= x.shape[1]
            or any(w[min(int(k / long), len(w) - 1)] for w, k in zip(words, (j[0], j[0], s, s), strict=False))
        ):
            continue
        a, b = x[:, j], y[:, i]
        r = np.abs(a @ b.T) / np.maximum(np.sqrt((a**2).sum(1))[:, None] * np.sqrt((b**2).sum(1))[None], 1e-9)
        if r.max(0).min() > 0.4:  # both neighbours show something that this side sees, too
            out.append(r[0, 1] + r[1, 0] - r[0, 0] - r[1, 1])
    return float(np.median(out)) if len(out) >= 10 else 0.0


@check("F7", "ask")
def right_sides(n: Night) -> Iterator[Finding]:
    """Left is left and right is right on both devices."""
    if (n.cross or 0) > 0.05:
        who = (
            ""
            if not n.inner
            else (
                f" The sleep lab's other electrodes ({' and '.join(b for _, b in n.spec['sides'])}) say that the"
                f" mistake is in the recording of the {'sleep lab' if n.inner > 0 else 'headband'}."
            )
        )
        yield Finding(
            "F7",
            "ask",
            "both",
            "Left and right look exchanged: each headband channel fits the other side of the head better." + who,
            "Please check where each electrode was placed. We keep the night, but do not exchange the channels without"
            " your answer.",
        )


@check("F8", "fixed")
def right_way_up(n: Night) -> Iterator[Finding]:
    """No channel is upside down."""
    if n.map and n.map.same:
        for (a, b), sign in zip(n.spec["pairs"], n.map.signs, strict=True):
            if sign < 0:
                yield Finding(
                    "F8",
                    "fixed",
                    f"{a} and {b}",
                    "One of these two channels is upside down (plus and minus exchanged). We turned the headband's"
                    " channel.",
                    "Please check the order of the electrodes in the export settings.",
                )


@check("F9", "fixed")
def steady_clock(n: Night) -> Iterator[Finding]:
    """The clocks of both devices agree during the whole night. Drift and jumps are measured and removed."""
    m = n.map
    if not (m and m.same):
        return
    for j in m.jumps:
        lost = abs(j.size) >= n.spec["limits"]["lost"]
        why = {
            "reference": f" The sleep lab's recording paused there for {j.silent:.0f} seconds.",
            "device": f" The device was silent there for {j.silent:.0f} seconds.",
        }.get(j.who, " The file does not show any break there.")
        size = f"{abs(j.size):.1f} seconds" if abs(j.size) >= 1 else f"{abs(j.size) * 1000:.0f} milliseconds"
        yield Finding(
            "F9",
            "ask" if lost else "fixed",
            f"device, {clock_time(j.at)}",
            f"The clocks jump by {size}." + why + " We corrected it.",
            "Please check what happened at this time." if lost else "",
        )


@check("F10", "ask")
def right_start(n: Night) -> Iterator[Finding]:
    """The start times in both files are right: their difference is the one that the signals show."""
    a, b = n.start.get("reference"), n.start.get("device")
    if n.map and n.map.same and a and b:
        wrong = (b - a).total_seconds() - float(n.map.to_reference(0.0))
        if abs(wrong) > n.spec["limits"]["start"]:
            hint = (
                " This looks like daylight saving time."
                if abs(abs(wrong) - 3600) < 120
                else " This looks like morning and evening exchanged." if abs(abs(wrong) - 43200) < 300 else ""
            )
            size = clock_time(abs(wrong)) if abs(wrong) >= 3600 else f"{abs(wrong) / 60:.0f} minutes"
            yield Finding(
                "F10",
                "ask",
                "both",
                f"One of the two start times is wrong by {size}." + hint + " The signals gave us the right position.",
                "Please set the clock of the device or of the computer.",
            )


@check("F11", "stop")
def only_once(n: Night) -> Iterator[Finding]:
    """This recording was not delivered before under another name."""
    for mark in fingerprints(n):
        other = n.known.get(mark)
        if other and other != n.name:
            yield Finding(
                "F11",
                "stop",
                "device",
                f"We already have this recording, under the name {other}.",
                "Please tell us which name is right.",
            )
            return


@check("F12", "ask")
def long_enough(n: Night) -> Iterator[Finding]:
    """The night is long enough."""
    for side, parts in n.channels.items():
        hours = max((len(c.data) / c.rate for c in parts.values()), default=0) / 3600
        if 0 < hours < n.spec["limits"]["shortest_night"]:
            yield Finding(
                "F12",
                "ask",
                side,
                f"The recording is only {hours:.1f} hours long. We agreed on at least"
                f" {n.spec['limits']['shortest_night']}.",
                "Please tell us why it ended early.",
            )


def as_numbers(n: Night) -> np.ndarray:
    """Delivered stages -> 0 to 4, or -1 for everything that is not a stage."""
    codes = {str(k): v for k, v in n.spec["scores"]["codes"].items()}
    return np.array([scores.STAGES.index(codes[s]) if codes.get(s) in scores.STAGES else -1 for s in n.stages or []])


@check("S1", "ask")
def all_scored(n: Night) -> Iterator[Finding]:
    """The scores cover the whole recording of the sleep lab."""
    if n.stages is None:
        if not n.spec["scores"].get("later"):  # in some studies the scores come weeks after the recordings
            yield Finding("S1", "stop", "scores", "The file with the scores is missing.", "Please send it.")
    elif n.channels.get("reference"):
        need = max(len(c.data) / c.rate for c in n.channels["reference"].values()) / n.spec["scores"]["epoch"]
        if abs(len(n.stages) - need) > 2:
            yield Finding(
                "S1",
                "ask",
                "scores",
                f"There are scores for {len(n.stages)} epochs, but the recording has {need:.0f}.",
                (
                    "Please send the scores for the whole night."
                    if len(n.stages) < need
                    else "Please check whether the scores belong to this recording."
                ),
            )


@check("S2", "stop")
def known_stages(n: Night) -> Iterator[Finding]:
    """Only the agreed codes are used for the sleep stages."""
    new = sorted(set(n.stages or []) - {str(k) for k in n.spec["scores"]["codes"]})
    if new:
        yield Finding(
            "S2",
            "stop",
            "scores",
            f"The scores contain codes that we do not know: {', '.join(repr(v) for v in new[:5])}.",
            "Please export the scores with the agreed codes ("
            + ", ".join(f"{k} = {v}" for k, v in n.spec["scores"]["codes"].items())
            + ").",
        )


@check("S3", "ask")
def scores_in_time(n: Night) -> Iterator[Finding]:
    """The scores start at the same moment as the recording."""
    fit = n.fit
    if fit and fit[1] >= scores.CLEAR and abs(fit[0]) >= n.spec["limits"]["late_scores"]:
        yield Finding(
            "S3",
            "ask",
            "scores",
            f"The scores are {abs(fit[0])} epochs ({abs(fit[0]) * n.spec['scores']['epoch'] / 60:.1f} minutes) too"
            f" {'late' if fit[0] > 0 else 'early'}, compared with the brain signals.",
            "Please check at which moment the scoring was started.",
        )


@check("S4", "ask")
def scores_of_this_night(n: Night) -> Iterator[Finding]:
    """The scores follow the brain signals of this night."""
    if n.fit and n.fit[1] < scores.CLEAR:
        yield Finding(
            "S4",
            "ask",
            "scores",
            "The scores do not follow the changes of the brain signals. They may belong to another night.",
            "Please check the name of the score file.",
        )


ADVICE = {
    "silent": "Please check the battery, the radio connection and the plugs.",
    "clipped": "Please check whether the electrode sits firmly.",
    "too weak": "Please check whether the electrode touches the skin.",
    "too strong": "Please check whether the electrode sits firmly.",
    "mains hum": "Please check the ground electrode, and keep chargers and cables away from the bed.",
    "noisy": "Please check the contact of the electrode; a tense forehead can also be the reason.",
}


@check("Q1", "ask")
def good_signal(n: Night) -> Iterator[Finding]:
    """Every channel of a pair has a good signal for most of the night."""
    for name in [c for pair in n.spec["pairs"] for c in pair]:
        words = n.words.get(name)
        if words is None or len(words) == 0 or np.mean(words == 0) >= n.spec["limits"]["usable"]:
            continue
        main = quality.WORDS[np.bincount(words[words > 0]).argmax()]
        bad = clock.runs(words > 0, 20)
        long = max(bad, key=lambda r: r[1] - r[0]) * quality.EPOCH if len(bad) else None
        when = "" if long is None else f" The longest bad part is from {clock_time(long[0])} to {clock_time(long[1])}."
        yield Finding(
            "Q1",
            "ask",
            name,
            f"Only {np.mean(words == 0):.0%} of the night has a good signal. The main reason: {main}." + when,
            ADVICE[main],
        )


@check("P1", "ask")
def person_known(n: Night) -> Iterator[Finding]:
    """The sleeper is in the list of people, with a possible age and sex."""
    spec = n.spec["people"]
    if n.person is None:
        yield Finding("P1", "ask", "people", "This night is not in the list of people.", "Please add it.")
        return
    try:
        age = float(n.person.get("age", ""))
    except ValueError:
        age = np.nan
    if not spec["age"][0] <= age <= spec["age"][1]:
        yield Finding(
            "P1",
            "ask",
            "people",
            f"The age is missing or impossible for this study (allowed: {spec['age'][0]} to {spec['age'][1]} years).",
            "Please correct the list.",
        )
    if n.person.get("sex") not in spec["sex"]:
        yield Finding(
            "P1",
            "ask",
            "people",
            f"The entry for sex is not one of the agreed codes ({', '.join(spec['sex'])}).",
            "Please correct the list.",
        )


def fingerprints(n: Night) -> list[str]:
    """Short marks of the device's signal, taken every half hour.

    A second copy has the same marks, whatever its name is.
    """
    out = []
    for name, c in n.channels.get("device", {}).items():
        x, long = np.round(np.nan_to_num(c.data), 1), int(c.rate * 10)
        for i in range(0, len(x) - long, int(c.rate * 1800)):
            if np.std(x[i : i + long]) > 1:
                out.append(hashlib.sha256(name.encode() + x[i : i + long].astype("<f4").tobytes()).hexdigest()[:16])
    return out


def measure(n: Night) -> Night:
    """The slow measurements that several checks need. What is already known is not measured again."""
    if n.complete():
        if n.map is None:
            n.map = clock.align(n.pairs)
        for side, k in (("reference", 0), ("device", 1)):
            for c in (pair[k] for pair in n.spec["pairs"]):
                if c not in n.words:
                    n.words[c] = quality.judge(n.channels[side][c])
        if n.cross is None and n.map.same and len(n.spec["pairs"]) > 1:
            n.cross = crossed(
                *n.pairs[:2],
                [n.words[c] for c in (*(a for a, _ in n.spec["pairs"][:2]), *(b for _, b in n.spec["pairs"][:2]))],
                n.map,
            )
        sides = [tuple(n.channels["reference"].get(c) for c in pair) for pair in n.spec.get("sides", [])]
        if (
            n.inner is None
            and (n.cross or 0) > 0.05
            and len(sides) == 2
            and all(c is not None for pair in sides for c in pair)
        ):
            n.inner = crossed(*sides, [n.words[a] for a, _ in n.spec["sides"]])
    parts = [n.channels["reference"][c] for c in wanted(n.spec["reference"]) if c in n.channels.get("reference", {})]
    if n.signs is None and parts:
        n.signs = scores.signs_of_sleep(parts)
    if n.fit is None and n.stages and n.signs is not None:
        n.fit = scores.place(np.array(n.stages), n.signs)
    return n


def inspect(n: Night) -> list[Finding]:
    """All checks for one night. After a broken file only the checks that still make sense are done."""
    measure(n)
    return [f for _, _, function in CHECKS.values() for f in function(n)]


# ------------------------------------------------------------------ the agreement as a document


def describe(spec: dict) -> str:
    """docs/TRANSFER_SPEC.md: what a site has to send.

    Written from the agreement file and from the checks themselves.
    """
    codes, limits, people = spec["scores"]["codes"], spec["limits"], spec["people"]
    out = [
        f"# What to send us: {spec['name']}",
        "",
        "<!-- Written by `twoclocks docs`. Please change specs/ or the checks, not this file. -->",
        "",
        f"Version {spec['version']}. {spec['purpose']}",
        "",
    ]
    out += ["## The files of one night", "", "| what | file name |", "|---|---|"]
    words = {
        "reference": "recording of the sleep lab (EDF)",
        "device": "recording of the headband (EDF)",
        "scores": "sleep stages from the expert (table with tabs)",
        "people": "list of people (one table for the whole study)",
    }
    out += [f"| {words[k]} | `{v.format(night='NIGHT')}` |" for k, v in spec["files"].items()]
    out += [
        "",
        "`NIGHT` is the code of the night. Please never write a name or a birth date into a file or a file name.",
        "",
    ]
    out += ["## Channels", "", "| device | samples per second | must be there | welcome |", "|---|---|---|---|"]
    for side in ("reference", "device"):
        s = spec[side]
        needed = ", ".join(c if isinstance(c, str) else " or ".join(c) for c in s["needed"])
        out.append(f"| {s['device']} | {s['rate']} | {needed} | {', '.join(s['welcome'])} |")
    out += [
        "",
        "These electrodes sit next to each other, so we compare them: "
        + ", ".join(f"{a} with {b}" for a, b in spec["pairs"])
        + ".",
        "",
    ]
    out += [
        "## Sleep stages",
        "",
        f"One row for every {spec['scores']['epoch']} seconds, in the column `{spec['scores']['column']}`: "
        + ", ".join(f"{k} = {v}" for k, v in codes.items())
        + ".",
        "",
    ]
    out += [
        "## List of people",
        "",
        (
            f"One row per night: `{people['name']}`, age ({people['age'][0]} to {people['age'][1]} years) and sex"
            f" ({', '.join(people['sex'])})."
        ),
        "",
    ]
    out += [
        "## What we check when a night arrives",
        "",
        (
            "You get an answer within minutes, while the person and the device are still there. There are three kinds"
            " of answers:"
        ),
        "",
    ]
    out += [f"- **{k}**: {v}" for k, v in LEVELS.items()]
    out += ["", "| check | what must be true | if not |", "|---|---|---|"]
    out += [f"| {number} | {text} | {level} |" for number, (level, text, _) in CHECKS.items()]
    out += [
        "",
        "## Limits",
        "",
        f"- A night has at least {limits['shortest_night']} hours.",
        f"- Each compared channel has a good signal for at least {limits['usable']:.0%} of the night.",
        f"- Start times in the files are right to {limits['start']} seconds.",
        f"- Scores start at the right epoch; from {limits['late_scores']} epochs on we ask.",
        f"- If {limits['lost']} seconds or more are missing inside a recording, we ask what happened.",
        "",
    ]
    out += [
        "## What a good signal is",
        "",
        "For every 30 seconds each channel gets one word, from its own signal:",
        "",
        "| word | meaning | what helps |",
        "|---|---|---|",
    ]
    meaning = {
        "silent": "the signal does not change at all",
        "clipped": "the signal hits the end of the device's range",
        "too weak": "smaller than any brain signal",
        "too strong": "larger than any brain signal",
        "mains hum": "strong hum from the electric power line",
        "noisy": "fast noise, mostly from muscles or a loose contact",
    }
    out += [f"| {w} | {meaning[w]} | {ADVICE[w]} |" for w in quality.WORDS[1:]]
    return "\n".join(out) + "\n"
