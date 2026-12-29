"""The experiments on made-up nights: every question gives an answer, and the report can be written from it."""

import io
import json
import tarfile

import numpy as np
import pytest
import yaml
from conftest import ROOT

from twoclocks import clock, delivery, fake, faults, report, sources, study, validate, words


@pytest.fixture(scope="module")
def run(site, spec, tmp_path_factory):
    out = tmp_path_factory.mktemp("run")
    for name, others in (
        ("night-01", [("night-05", False), ("night-02", False)]),
        ("night-03", [("night-01", False), ("night-05", False)]),
    ):
        study.one_night(name, others, str(site[0]), spec, 1, str(out))
    return out


def test_one_night_answers_every_question(run):
    n = json.loads((run / "night-03.json").read_text(encoding="utf-8"))
    ours, line = (n["q1"]["left"][k]["q95"] for k in ("TwoClocks", "one line"))
    assert ours < 1 and line > 20
    known = n["q2"]["TwoClocks"]
    assert known["q95"] < 2 and known["false"] == [] and all(j["found"] for j in known["jumps"] if j["visible"])
    assert [p["accepted"] for p in n["q3"]] == [False, False]
    assert set(n["q5"]["faults"]) == set(faults.FAULTS)
    assert np.array(n["q6"]["counts"])[0, 0] > 300
    assert n["q7"]["repaired"]["spindle band"]["median"] > 0.9 > n["q7"]["as published"]["spindle band"]["median"]


def test_a_folder_without_nights_is_explained(tmp_path):
    with pytest.raises(SystemExit, match="runs/main/test"):
        report.write(tmp_path, tmp_path / "docs")
    assert not (tmp_path / "docs").exists()


def test_the_report(run, tmp_path):
    for p in run.glob("night-*"):  # the report expects the names of BOAS
        (tmp_path / p.name.replace("night-0", "sub-")).write_bytes(
            p.read_bytes().replace(b'"night": "night-0', b'"night": "sub-') if p.suffix == ".json" else p.read_bytes()
        )
    (tmp_path / "README.md").write_text(f"before\n{report.MARKS[0]}\nold\n{report.MARKS[1]}\nafter\n", encoding="utf-8")
    (tmp_path / "pulse.json").write_text(
        json.dumps([
            {"night": "sub-1", "pulse": False},
            {
                "night": "sub-3",
                "pulse": True,
                "jumps": [{"at": 1, "eeg": 180.0, "pulse": {"ms": 170.0, "windows": [20, 20]}}],
                "quiet": {"ms": -4.0, "windows": [20, 20]},
            },
        ]),
        encoding="utf-8",
    )
    report.write(tmp_path, tmp_path / "docs")
    text = (tmp_path / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    assert (
        "For 1 of the 1 jumps" in text
        and "differs by 10 ms" in text
        and "neighbouring heart beat" not in text
        and "Corrected" not in text
    )
    assert all(f"## Q{k}." in text for k in (1, 2, 3, 5, 6, 7, 10)) and "nan" not in text.lower()
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert (
        readme.startswith("before\n") and readme.endswith("\nafter\n") and "old" not in readme and "TwoClocks" in readme
    )
    assert (
        {p.name for p in (tmp_path / "docs" / "figures").glob("*.png")}
        == {"night.png", "clocks.png", "errors.png", "pulse.png", "use.png"}
    )
    numbers = json.loads((tmp_path / "docs" / "results.json").read_text(encoding="utf-8"))
    assert numbers["q1"]["aligned"] == 2 and numbers["q1"]["with jumps"] == 1 and len(words.verdicts(numbers)) == 8


def test_a_night_that_cannot_be_used_does_not_stop_the_study(site, spec, tmp_path):
    study.one_night("night-11", [("night-01", False)], str(site[0]), spec, 1, str(tmp_path))
    n = json.loads((tmp_path / "night-11.json").read_text(encoding="utf-8"))
    assert "map" not in n and n["q5"]["faults"] == {} and [f["check"] for f in n["q5"]["untouched"]] == ["F6"]


def ecg(rng, seconds, rate):
    """A made-up heart: one spike per beat, about 60 beats per minute, never quite regular."""
    beats = np.cumsum(rng.normal(1.0, 0.08, int(seconds * 1.2)))
    t = np.arange(int(seconds * rate)) / rate
    x = np.zeros(len(t))
    for b in beats[beats < seconds - 1]:
        i = slice(max(0, int((b - 0.2) * rate)), int((b + 0.2) * rate))
        x[i] += 900 * np.exp(-0.5 * ((t[i] - b) / 0.012) ** 2) - 200 * np.exp(-0.5 * ((t[i] - b - 0.04) / 0.015) ** 2)
    return x


def test_four_devices(tmp_path):
    from twoclocks import edf

    rng, seconds, rate = np.random.default_rng(0), 3600, 256
    heart = edf.Channel((ecg(rng, seconds, rate)).astype(np.float32), rate, "uV", (-5000.0, 5000.0))
    columns, clocks = [], {
        "NEXUS": faults.Disturbance(says=128 / 125),
        "FAROS": faults.Disturbance(start=40, drift=150e-6),
        "HX": faults.Disturbance(start=300),
        "SOT": faults.Disturbance(start=9, drift=-20e-6),
    }
    for name, d in clocks.items():
        c = faults.disturb(heart, d)
        edf.write(
            tmp_path / f"x001_{name}.edf",
            edf.Recording({
                "ECG": edf.Channel(
                    c.data + rng.normal(0, 15, len(c.data)).astype(np.float32), rate, "uV", (-5000.0, 5000.0)
                )
            }),
        )
        columns.append(np.round(heart.data + rng.normal(0, 15, len(heart.data))))
    np.stack(columns, 1).astype("<i2").tofile(tmp_path / "x001.dat")
    lines = (
        [f"x001 4 {rate} {len(heart.data)}"]
        + [f"x001.dat 16 1000/mV 16 0 0 0 0 {label}" for label in sources.DEVICES.values()]
    )
    (tmp_path / "x001.hea").write_text("\n".join(lines), encoding="latin-1")
    out = study.q4_devices("x001", str(tmp_path))
    assert len(out["pairs"]) == 3 and all(
        v["same"] and v["expert"] and v["against expert"]["q95"] < 2 for v in out["pairs"].values()
    )
    assert (
        out["pairs"]["FAROS"]["ratio"] == pytest.approx(1.024)
        and len(out["loops"]) == 4
        and max(v["q95"] for v in out["loops"].values()) < 3
    )
    numbers = report.q4([out])
    assert numbers["aligned"] == 3 and numbers["wrong rates"] == ["x001"]


def test_five_experts(tmp_path):
    """Made-up experts who are right in 85 % of the epochs, packed like the original files."""
    rng, buffer = np.random.default_rng(0), io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for night in range(8):
            truth = np.repeat(rng.integers(0, 5, 300), rng.integers(2, 20, 300))[:900]
            people = (
                {f"scorers/dodo/scorer_{k}": 0.85 for k in range(1, 6)}
                | {"results/dodo/base_models/SimpleNet": 0.82}
            )
            for name, right in people.items():
                text = json.dumps(np.where(rng.random(900) < right, truth, rng.integers(0, 5, 900)).tolist()).encode()
                info = tarfile.TarInfo(f"pack/{name}/{night:08d}-aaaa.json")
                info.size = len(text)
                tar.addfile(info, io.BytesIO(text))
    (tmp_path / "dreem.tar.gz").write_bytes(buffer.getvalue())
    out = json.loads(json.dumps(study.q8_scorers(str(tmp_path), "dodo", 1), default=float))
    a, b = report.q8(out), report.q9(out)
    table = a["table"]
    assert out["nights"] == 8 and out["odd files"] == [] and b["moved"] == [8, 8] and b["other night"] == [8, 8]
    assert table["one expert"]["kappa"] < table["one expert, second look where the computer disagrees"]["kappa"]
    assert (
        1
        < table["one expert, second look where the computer disagrees"]["cost"]
        < 1.5
        < table["two experts, a third decides"]["cost"]
    )


def test_the_program_starts_where_all_experts_have_scored():
    experts = np.full((5, 100), 2)
    experts[0, :7], experts[3, :12], experts[2, 95:] = -1, -1, -1  # all five have scored epochs 12 to 94
    program = np.arange(83) % 5
    placed = sources.in_place("a night", experts, program)
    assert np.array_equal(placed[12:95], program) and (placed[:12] == -1).all() and (placed[95:] == -1).all()
    whole = np.arange(100) % 5
    assert np.array_equal(sources.in_place("a night", experts, whole)[12:95], whole[12:95])
    with pytest.raises(ValueError, match="82 epochs"):
        sources.in_place("a night", experts, program[:-1])


def test_a_long_pause_that_the_night_had_before_is_no_false_jump(spec, tmp_path):
    """The headband was silent for 400 s, and its clock jumped. The known errors come on top of that."""
    parts, stage = fake.night(240, 77, faults.Disturbance(drift=15e-6, breaks=[(3300.0, 400.15, 400.0)]))
    fake.write(tmp_path, "night-01", spec, parts, stage)
    (tmp_path / spec["files"]["people"]).write_text(
        "participant_id\tpid\tsex\tage\nnight-01\t1\tF\t30\n", encoding="utf-8"
    )
    n = delivery.measure(delivery.read_night(tmp_path, "night-01", spec))
    assert [j.size for j in n.map.jumps] == [pytest.approx(0.156, abs=0.002)] and n.map.jumps[0].silent > 390
    maps = [clock.align([p], (n.map.ratio,)) for p in n.pairs]
    known = study.q2_known(n, maps, np.random.default_rng(5))["TwoClocks"]
    assert known["q95"] < 2 and known["false"] == []


def test_design_and_test_do_not_share_people(tmp_path):
    config = yaml.safe_load((ROOT / "configs" / "main.yaml").read_text(encoding="utf-8"))
    (tmp_path / "boas").mkdir()
    rows = ["participant_id\tpid\tsex\tage"] + [f"sub-{k}\t{k}\tF\t30" for k in range(1, 129)]
    (tmp_path / "boas" / "participants.tsv").write_text("\n".join(rows), encoding="utf-8")
    a, b = (study.split(config, part, tmp_path) for part in ("design", "test"))
    assert len(a[0]) == 32 and len(b[0]) == 96 and not {n for n, _ in a[0]} & {n for n, _ in b[0]}
    assert len(a[1]) == 4 and len(b[1]) == 9 and not set(a[1]) & set(b[1]) and (a[2], b[2]) == ("dodh", "dodo")


def test_agreement_rates_by_hand():
    m = np.zeros((5, 5))
    m[0, 0], m[0, 2], m[2, 2], m[2, 0], m[4, 4] = 8, 2, 27, 3, 10
    r = validate.rates(m)
    assert r[1] == pytest.approx(45 / 50) and r[2] == pytest.approx(0.8) and r[4] == pytest.approx(0.9)
    assert r[7] == pytest.approx(37 / 40) and r[9] == pytest.approx(18 / 20)  # not wake, not N2
    chance = (10 * 11 + 30 * 29 + 10 * 10) / 2500
    assert r[0] == pytest.approx((0.9 - chance) / (1 - chance))
    assert np.allclose(validate.rates(np.stack([m, m])), r)


def test_planning_the_next_study():
    rng = np.random.default_rng(3)
    each = (
        np.stack([
            rng.multinomial(160, p, 1)[0]
            for _ in range(50)
            for p in [np.full(5, 0.05) + 0.75 * np.eye(5)[k] for k in range(5)]
        ])
        .reshape(50, 5, 5)
        .astype(float)
    )
    good = validate.planning(each, (10, 40), 200)
    assert good[10]["all"] > 0.95 and good[40]["all"] == 1
    # one fifth of N3 becomes N2: 64 % are right
    each[:, 3] = each[:, 3] @ np.array(
        [[1, 0, 0, 0, 0], [0, 1, 0, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0.2, 0.8, 0], [0, 0, 0, 0, 1.0]]
    )
    bad = validate.planning(each, (10, 40), 200)
    assert bad[40]["N3"] == 0 and bad[40]["all"] == 0 and bad[40]["kappa"] == 1 and bad[40]["N2"] > 0.95
    noisy = (
        np.stack([
            rng.multinomial(160, 0.6 * p + 0.4 * rng.dirichlet(np.ones(5)), 1)[0] for _ in range(60) for p in np.eye(5)
        ])
        .reshape(60, 5, 5)
        .astype(float)
    )
    # 68 % are right: hopeless, but never by chance either
    chance = [validate.planning(noisy, (n,), 400)[n]["W"] for n in (10, 40)]
    assert max(chance) <= 0.05


def test_measures_of_a_night():
    night = np.array([0] * 10 + [1] * 2 + [2] * 20 + [0] * 4 + [3] * 10 + [4] * 6 + [-1] * 3)
    asleep, efficiency, until, awake, rem, *parts = validate.night_measures(night)
    assert (asleep, until, awake, rem, parts) == (19, 5, 2, 18, [1, 10, 5, 3])
    assert efficiency == pytest.approx(100 * 38 / 52)


def test_intervals_keep_the_nights_of_a_person_together():
    rng = np.random.default_rng(0)
    people = np.repeat(np.arange(20), 5)
    values = np.repeat(rng.normal(0, 1, 20), 5)
    low, high = report.interval(values, people)
    single = report.interval(values, np.arange(100))
    assert high - low > 1.7 * (single[1] - single[0])
