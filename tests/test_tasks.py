"""Scoring tasks: fair, blind, and back again without mixing up two nights."""

import csv
from collections import Counter

import numpy as np
import pytest

from twoclocks import cli, edf, pipeline, scorers, tasks

EXPERTS = ["anna", "ben", "chris"]


def test_every_night_is_scored_and_the_work_is_spread_evenly():
    nights = [f"n{k}" for k in range(130)]
    rows = tasks.assign(nights, EXPERTS, 10, 4)
    assert sorted(r["night"] for r in rows if r["kind"] == "first") == sorted(nights)
    twice = [r for r in rows if r["kind"] == "hidden second"]
    assert len(twice) == 13 and all(
        r["expert"] != next(f["expert"] for f in rows if f["night"] == r["night"] and f["kind"] == "first")
        for r in twice
    )
    load = Counter(r["expert"] for r in rows)
    assert max(load.values()) - min(load.values()) <= 1
    assert len({r["task"] for r in rows}) == len(rows)
    assert rows == tasks.assign(nights, EXPERTS, 10, 4) and rows != tasks.assign(nights, EXPERTS, 10, 5)
    assert (
        {r["kind"] for r in tasks.assign(nights, ["anna"], 10)}
        == {"first"}
    ), "with one expert there is nobody for a second scoring"


@pytest.fixture(scope="module")
def handed_out(site, spec, tmp_path_factory):
    out = tmp_path_factory.mktemp("work") / "round-1"
    rows = tasks.assign([f"night-0{k}" for k in range(1, 7)], EXPERTS, 2, 1)
    tasks.hand_out(site[0], spec, rows, out)
    return out, rows


def test_an_expert_cannot_see_whose_night_it_is(handed_out, site, spec):
    out, rows = handed_out
    for r in rows:
        path = out / r["expert"] / f"{r['task']}.edf"
        raw, own = path.read_bytes(), edf.read(path)
        lab = edf.read(site[0] / spec["files"]["reference"].format(night=r["night"]))
        assert r["night"].encode() not in raw[:5000] and b"HB_" not in raw[:5000]
        assert (own.start.year, own.start.month, own.start.day) == (1985, 1, 1) and own.start.time() == lab.start.time()
        assert (
            np.abs(own.channels["PSG_F3"].data - lab.channels["PSG_F3"].data).max() < 0.2
        ), "the signal itself is untouched"
    assert "key" not in {p.stem for e in EXPERTS for p in (out / e).iterdir()}
    with pytest.raises(FileExistsError):
        tasks.hand_out(site[0], spec, rows, out)


def test_the_answers_find_their_nights_again(handed_out, spec, site, tmp_path, capsys):
    out, rows = handed_out
    assert tasks.collect(out)[0] == {}
    with pytest.raises(SystemExit):
        cli.main(["scorers", str(out), "--out", str(tmp_path / "report.md")])
    assert "no night was scored by two experts yet" in capsys.readouterr().err
    truth, last = {}, rows[-1]
    for r in rows[:-1]:  # one task stays unfinished
        path = out / r["expert"] / f"{r['task']}.csv"
        with (site[0] / spec["files"]["scores"].format(night=r["night"])).open(newline="", encoding="utf-8") as f:
            truth[r["night"]] = [int(v["stage_hum"]) for v in csv.DictReader(f, delimiter="\t")]
        assert len(path.read_text(encoding="utf-8").splitlines()) == 241
        path.write_text(
            "epoch,stage\n" + "".join(f"{i + 1},{scorers.STAGES[s]}\n" for i, s in enumerate(truth[r["night"]])),
            encoding="utf-8",
        )
    nights, progress = tasks.collect(out)
    assert all(y.tolist() == truth[n] for n, files in nights.items() for y in files.values())
    assert (
        sum(done for done, _ in progress.values()) == len(rows) - 1
        and progress[last["expert"]][0] == progress[last["expert"]][1] - 1
    )
    cli.main(["scorers", str(out), "--out", str(tmp_path / "report.md")])
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Finished tasks:" in text and "in 100% of the epochs" in text


def test_recordings_may_arrive_before_their_scores(site, spec, tmp_path):
    name = "night-01"
    for side in ("reference", "device"):
        path = tmp_path / "in" / spec["files"][side].format(night=name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((site[0] / spec["files"][side].format(night=name)).read_bytes())
    (tmp_path / "in" / spec["files"]["people"]).write_bytes((site[0] / spec["files"]["people"]).read_bytes())
    row = pipeline.one(tmp_path / "in", name, {**spec, "scores": {**spec["scores"], "later": True}}, tmp_path / "out")
    assert (row["status"], row["scored"], row["stages"]) == ("ready", False, "")
    assert pipeline.one(tmp_path / "in", name, spec, tmp_path / "out")["status"] == "stopped"
