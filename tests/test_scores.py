import numpy as np
import pytest

from twoclocks import scores


def test_kappa():
    a = np.array([0, 0, 1, 1, 2, 2, 3, 3, 4, 4])
    assert scores.kappa(a, a) == 1
    assert scores.kappa(a, np.roll(a, 1)) == pytest.approx((0.5 - 0.2) / 0.8)
    assert scores.kappa(np.array([0, 0, 1, -1]), np.array([0, 0, 1, 2])) == 1  # epochs without a stage do not count
    assert np.isnan(scores.kappa(np.array([-1]), np.array([0])))


def test_consensus_in_a_tie_follows_the_expert_who_agrees_best():
    y = np.array([[0, 1, 2, 2, 3, 0], [0, 1, 2, 2, 4, 1], [0, 1, 2, 2, 3, 1], [0, 0, 0, 0, 4, -1]])
    assert scores.consensus(y).tolist() == [0, 1, 2, 2, 3, 1]
    assert scores.consensus(np.array([[-1, 2], [-1, 2]])).tolist() == [-1, 2]


def test_a_second_look_never_invents_a_stage():
    rng = np.random.default_rng(0)
    first, second, computer = rng.integers(0, 5, (3, 1000))
    ask = first != computer
    final = scores.third_opinion(first, second, computer, ask)
    assert ((final == first) | (final == second)).all()
    assert (final[~ask] == first[~ask]).all()
    changed = final != first
    assert changed.any() and (final[changed] == computer[changed]).all()


@pytest.mark.parametrize("late", [-7, 3, 0, 12])
def test_scores_that_start_at_the_wrong_moment(good, late):
    y = np.array(good.stages)
    moved = np.r_[np.full(late, "0"), y[:-late]] if late > 0 else np.r_[y[-late:], np.full(-late, "0")] if late else y
    found, clear = scores.place(moved, good.signs)
    assert found == late and clear >= scores.CLEAR


def test_scores_of_another_night(good, other):
    assert scores.place(np.array(other.stages), good.signs)[1] < scores.CLEAR


def test_compare_files():
    rng = np.random.default_rng(5)
    truth = np.repeat(rng.integers(0, 5, 200), rng.integers(2, 20, 200))[:900]
    files = {f"expert {k}": np.where(rng.random(900) < 0.12, rng.integers(0, 5, 900), truth) for k in range(4)}
    assert all(v["word"] == "fits" and v["late"] == 0 for v in scores.compare_files(files).values())
    files["expert 2"] = np.r_[np.zeros(9, int), files["expert 2"][:-9]]
    files["expert 3"] = rng.permutation(files["expert 3"])
    out = scores.compare_files(files)
    assert (out["expert 2"]["word"], out["expert 2"]["late"]) == ("late or early", 9)
    assert out["expert 3"]["word"] == "does not fit"
