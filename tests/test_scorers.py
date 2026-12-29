"""The report about the experts of a scoring program."""

import csv

import numpy as np
import pytest

from twoclocks import cli, scorers


@pytest.fixture(scope="module")
def nights():
    """Six nights and five experts. Expert 4 scores too much N3, and one of the files of expert 1 is 6 epochs late."""
    rng = np.random.default_rng(11)
    out = {}
    for k in range(6):
        truth = np.repeat(rng.integers(0, 5, 160), rng.integers(2, 16, 160))[:800]
        files = {f"expert {e}": np.where(rng.random(800) < 0.1, rng.integers(0, 5, 800), truth) for e in range(1, 6)}
        files["expert 4"] = np.where((truth == 2) & (rng.random(800) < 0.5), 3, files["expert 4"])
        out[f"night-{k}"] = files
    out["night-2"]["expert 1"] = np.r_[np.zeros(6, int), out["night-2"]["expert 1"][:-6]]
    return out


def test_the_expert_with_another_rule_is_found(nights):
    r = scorers.compare(nights)
    more = r["experts"]["expert 4"]["more"]
    assert max(more, key=more.get) == "N3" and more["N3"] > 0.05 and min(more, key=more.get) == "N2"
    assert "more as N3" in scorers.advice("expert 4", r["experts"]["expert 4"]) or "less as N2" in scorers.advice(
        "expert 4", r["experts"]["expert 4"]
    )
    assert scorers.advice("expert 2", r["experts"]["expert 2"]) == "nothing to do"
    assert next(iter(r["disagree"])) == "N2 or N3"


def test_the_moved_file_is_found(nights):
    (odd,) = scorers.compare(nights)["odd"]
    assert (odd["night"], odd["expert"], odd["late"]) == ("night-2", "expert 1", 6)
    assert "6 epochs too late" in scorers.document(scorers.compare(nights), "test")


def test_the_entry_test_lets_experts_in_and_keeps_guesses_out(nights):
    rng = np.random.default_rng(2)
    many = {}
    for k in range(12):
        truth = np.repeat(rng.integers(0, 5, 160), rng.integers(2, 16, 160))[:800]
        many[f"night-{k}"] = {
            f"expert {e}": np.where(rng.random(800) < 0.2, rng.integers(0, 5, 800), truth) for e in range(1, 6)
        }
    test = scorers.entry(many, guess=0.4)
    assert test["mean kappa of 0.65"] == (1, 0) and scorers.choose(test) in scorers.MEANS
    means = [test[rule] for rule in scorers.MEANS]
    assert all(
        a[k] >= b[k] for a, b in zip(means, means[1:], strict=False) for k in (0, 1)
    ), "a stricter rule never lets more people in"
    assert f"Our rule for this group is a {scorers.choose(test)}" in scorers.document(
        scorers.compare(many), "test", (), test
    )
    assert scorers.entry(nights) == {}, "six nights are too few"


def test_agreement_by_hand():
    a, b = np.array([0, 0, 1, 1, 2, 2, 3, 3, 4, 4]), np.array([0, 0, 1, 2, 2, 2, 3, 3, 4, 4])
    r = scorers.compare({"n": {"x": a, "y": b}})
    assert r["same"] == pytest.approx(0.9) and r["disagree"]["N1 or N2"] == 1
    # the other one says N1 twice, y only once
    assert r["experts"]["y"]["agree"] == {"W": 1, "N1": 0.5, "N2": 1, "N3": 1, "REM": 1}
    assert r["experts"]["y"]["more"]["N2"] == pytest.approx(0.1) and r["odd"] == []


def test_a_table_from_a_scoring_program(nights, tmp_path):
    names = ["W", "N1", "N2", "N3", "R"]
    with (tmp_path / "round-1.csv").open("w", newline="", encoding="utf-8") as f:
        table = csv.writer(f)
        table.writerow(["night", "scorer", "epoch", "stage"])
        table.writerows(
            (n, s, i, names[v])
            for n, files in nights.items()
            for s, y in files.items()
            for i, v in enumerate(y)
            if not (s == "expert 2" and i == 5)
        )
    read = scorers.read(tmp_path / "round-1.csv")
    assert read["night-0"]["expert 2"][5] == -1, "a missing epoch is not scored"
    assert all(
        np.array_equal(read[n][s], y) for n, files in nights.items() for s, y in files.items() if s != "expert 2"
    )
    cli.main(["scorers", str(tmp_path / "round-1.csv"), "--out", str(tmp_path / "report.md")])
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert text.startswith("# Scoring report: round-1") and "| expert 4 |" in text
