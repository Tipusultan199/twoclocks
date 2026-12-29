"""The whole way of a delivery: twelve made-up nights in, a data set, a register, letters and a dashboard out."""

import json
import re

import numpy as np
import pytest
import yaml
from conftest import ROOT

from twoclocks import cli, clock, delivery, onda, pipeline

EXPECTED = {
    "night-01": ("ready", set()),
    "night-02": ("ready", set()),
    "night-03": ("ready", {"F9"}),
    "night-04": ("question", {"F7"}),
    "night-05": ("ready", set()),
    "night-06": ("ready", {"F4"}),
    "night-07": ("stopped", {"F1", "F12"}),
    "night-08": ("stopped", {"F2"}),
    "night-09": ("question", {"Q1"}),
    "night-10": ("question", {"S3"}),
    "night-11": ("stopped", {"F6"}),
    "night-12": ("stopped", {"F11"}),
}


@pytest.fixture(scope="module")
def curated(site, spec, tmp_path_factory):
    out = tmp_path_factory.mktemp("curated")
    (out / "agreement.yaml").write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    said = []
    pipeline.curate(site[0], out / "agreement.yaml", [], out, 2, said.append)
    return out, json.loads((out / "register.json").read_text(encoding="utf-8")), said


def test_every_night_gets_the_right_answer(curated):
    rows = curated[1]["nights"]
    assert {r["night"]: (r["status"], {f["check"] for f in r["findings"]}) for r in rows} == EXPECTED


def test_the_texts_count_the_mistakes_of_the_demo(site, spec):
    assert sum(map(bool, site[1].values())) == 9
    assert [
        sum(s == status and bool(checks) for s, checks in EXPECTED.values())
        for status in ("ready", "question", "stopped")
    ] == [2, 3, 4]
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "nine of them with a mistake" in text and "nine of them with a mistake" in spec["purpose"]
    assert (
        "Two mistakes are corrected automatically, three lead to a question to the site, and four nights are stopped."
        in text
    )


def test_only_nights_that_may_be_used_are_stored(curated):
    out = curated[0]
    assert sorted(p.name for p in (out / "samples").iterdir()) == [
        n.replace("-", "_") for n, (status, _) in EXPECTED.items() if status != "stopped"
    ]


@pytest.mark.parametrize("night", ["night-03", "night-06"])
def test_stored_signals_are_on_one_clock(curated, night):
    out = curated[0]
    lab, band = onda.load(out, night, "reference"), onda.load(out, night, "device")
    assert lab["psg_f3"].rate == band["hb_1"].rate == 128 and len(lab["psg_f3"].data) == len(band["hb_1"].data)
    for part in np.array_split(np.arange(len(lab["psg_f3"].data)), 6):  # also at the end of the night
        a, b = lab["psg_f3"].data[part], band["hb_1"].data[part]
        ok = np.isfinite(b) & (b != 0)
        assert np.corrcoef(a[ok], b[ok])[0, 1] > 0.97


def test_the_record_shows_where_everything_comes_from(curated, site):
    out, register, _ = curated
    for r in register["nights"]:
        assert r["record"]["code"] and re.fullmatch(r"[0-9a-f]{16}", r["record"]["spec file"])
        assert all(re.fullmatch(r"[0-9a-f]{64}", v) for v in r["files"].values()) and len(r["files"]) == 2
    good = next(r for r in register["nights"] if r["night"] == "night-03")
    (jump,) = good["map"]["jumps"]
    assert jump["who"] == "device" and 0.17 < jump["size"] < 0.19


def test_the_clock_table_can_be_used_without_this_package(curated):
    """The example in corrections/README.md gives the same time map as the program."""
    code = re.search(r"```python\n(.*?)```", (ROOT / "corrections" / "README.md").read_text(encoding="utf-8"), re.S)[1]
    space: dict = {}
    exec(code, space)
    out, register, _ = curated
    for r in (r for r in register["nights"] if "map" in r):
        m = clock.Alignment(True, [clock.Piece(**p) for p in r["map"]["pieces"]])
        samples = np.arange(0, int(m.pieces[-1].stop * r["map"]["rate"]), 997)
        got = space["lab_time"](out / "clocks.tsv", r["night"], samples)
        assert np.abs(got - m.to_reference(samples / r["map"]["rate"])).max() < 1e-4, r["night"]


def test_letters_are_for_people(curated):
    text = (curated[0] / "letters.md").read_text(encoding="utf-8")
    assert (
        "5 of 12 nights are ready" in text
        and "night-07: we cannot use this night yet" in text
        and "night-04: we have a question" in text
    )
    assert "night-01" not in text and "Traceback" not in text and "Doe" not in text


def test_the_dashboard_is_one_file_with_all_nights(curated):
    page = (curated[0] / "dashboard.html").read_text(encoding="utf-8")
    assert "/*DATA*/" not in page and page.count("</script>") == page.count("<script")
    assert not re.search(r"(src|href)=[\"']https?:", page), "the page must work without a network"
    assert all(n in page for n in EXPECTED) and "Doe" not in page


def test_the_same_input_gives_the_same_data_set(site, spec, tmp_path):
    rows = [pipeline.one(site[0], "night-03", spec, tmp_path / k) for k in "ab"]
    a, b = ((tmp_path / k / "samples" / "night_03" / "device.lpcm.zst").read_bytes() for k in "ab")
    assert a == b and rows[0] == rows[1]


def test_the_command_line(site, tmp_path, capsys):
    folder = site[0] / "night-03" / "eeg"
    files = [str(folder / f"night-03_task-Sleep_acq-{k}_eeg.edf") for k in ("psg", "headband")]
    cli.main(["align", *files, "--pair", "PSG_F3", "HB_1", "--save", str(tmp_path / "fixed.edf")])
    assert "the device was silent for 80 s" in capsys.readouterr().out
    cli.main(["align", files[0], str(tmp_path / "fixed.edf"), "--pair", "PSG_F3", "HB_1"])
    text = capsys.readouterr().out
    assert "Jump" not in text and "0.0 ppm" in text
    cli.main([
        "docs",
        "--spec",
        str(delivery.Path(__file__).parent.parent / "specs" / "boas.yaml"),
        "--out",
        str(tmp_path / "SPEC.md"),
    ])
    assert "What to send us" in (tmp_path / "SPEC.md").read_text(encoding="utf-8")
