"""Scoring tasks: who scores which night, without knowing whose night it is.

And the way back, from the answers to one table.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from . import edf
from .scorers import CODES, NIGHTS

LETTERS = list("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")  # without I, O, 0 and 1, which look alike
KEY = "key.csv"  # which task is which night; stays with the study team


def assign(nights: list[str], experts: list[str], repeat: int = 25, seed: int = 1) -> list[dict[str, str]]:
    """Every night goes to one expert, and one of ``repeat`` nights also to a second one, who is not told.

    The order is random, everybody gets the same number of tasks (or one more), and a code says nothing about its night.
    """
    rng, load, codes, rows = np.random.default_rng(seed), dict.fromkeys(experts, 0), set(), []

    def add(night: str, kind: str, busy: str = "") -> str:
        who = min((e for e in experts if e != busy), key=lambda e: (load[e], rng.random()))
        load[who] += 1
        while (code := "".join(rng.choice(LETTERS, 5))) in codes:
            pass
        codes.add(code)
        rows.append({"task": code, "expert": who, "night": night, "kind": kind})
        return who

    for i, night in enumerate(rng.permutation(nights).tolist()):
        first = add(night, "first")
        if len(experts) > 1 and i % repeat == 0:
            add(night, "hidden second", first)
    return [rows[i] for i in rng.permutation(len(rows))]


def hand_out(folder: Path, spec: dict, rows: list[dict[str, str]], out: Path) -> None:
    """A folder for every expert: recordings of the sleep lab under codes, each with an empty table for the stages.

    The files hold no name, no date and nothing from the headband. The time of day stays, because it helps to score.
    """
    out.mkdir(parents=True, exist_ok=True)
    # an existing key is never overwritten: without it, all answers would be lost
    with (out / KEY).open("x", newline="", encoding="utf-8") as f:
        table = csv.DictWriter(f, ["task", "expert", "night", "kind"])
        table.writeheader()
        table.writerows(rows)
    for r in rows:
        rec, place = edf.read(Path(folder) / spec["files"]["reference"].format(night=r["night"])), out / r["expert"]
        rec.start = rec.start and rec.start.replace(year=1985, month=1, day=1)
        place.mkdir(exist_ok=True)
        edf.write(place / f"{r['task']}.edf", rec)
        with (place / f"{r['task']}.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(
                [("epoch", "stage"), *((i + 1, "") for i in range(int(rec.seconds // spec["scores"]["epoch"])))]
            )


def collect(out: Path) -> tuple[NIGHTS, dict[str, tuple[int, int]]]:
    """Answers under the real names of the nights.

    -> stages by night and expert; finished tasks and all tasks by expert.
    """
    nights: NIGHTS = {}
    progress: dict[str, tuple[int, int]] = {}
    with (out / KEY).open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        with (out / r["expert"] / f"{r['task']}.csv").open(newline="", encoding="utf-8-sig") as f:
            stages = [v["stage"].strip() for v in csv.DictReader(f)]
        done = all(stages)  # a task counts when every epoch has an entry
        a, b = progress.get(r["expert"], (0, 0))
        progress[r["expert"]] = a + done, b + 1
        if done:
            nights.setdefault(r["night"], {})[r["expert"]] = np.array([CODES.get(s, -1) for s in stages])
    return nights, progress
