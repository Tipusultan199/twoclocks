"""Known clock errors must be found, and strangers must be refused."""

import numpy as np
import pytest

from twoclocks import baselines, clock, fake
from twoclocks.edf import Channel
from twoclocks.faults import Disturbance, disturb


@pytest.fixture(scope="module")
def night():
    parts = fake.night(160, 3)[0]
    return [(parts["reference"][a], parts["device"][b]) for a, b in (("PSG_F3", "HB_1"), ("PSG_F4", "HB_2"))]


def broken(night, d):
    return [(a, disturb(b, d)) for a, b in night]


def error(m, d, seconds, constant=True):
    """Milliseconds between the map that was found and the true one, every ten seconds.

    ``constant=False``: without the middle difference.
    """
    t = np.arange(20, seconds - 20, 10.0)
    true = d.old_time(t)
    ok = np.isfinite(true)
    e = 1000 * (m.to_reference(t[ok] / d.says / m.ratio) - true[ok])
    return np.abs(e if constant else e - np.median(e))


def test_nothing_is_wrong(night):
    m = clock.align(night)
    assert m.same and m.ratio == 1 and m.signs == (1, 1) and not m.jumps and len(m.pieces) == 1
    assert abs(m.pieces[0].shift) < 5e-4 and abs(m.pieces[0].drift) < 2e-7


def test_start_drift_and_jumps(night):
    d = Disturbance(start=431.7, drift=-85e-6, breaks=[(1900.0, 0.12, 0.0), (3500.0, 64.7, 65.0)])
    m = clock.align(broken(night, d))
    assert m.same and error(m, d, 160 * 30 - 431.7).max() < 2
    assert [(j.who, round(j.silent / 65)) for j in m.jumps] == [("nobody", 0), ("device", 1)]
    for found, (at, size) in zip(m.jumps, d.jumps(), strict=True):
        assert abs(found.at - at) < 2 and abs(found.size - size) < 0.002


@pytest.mark.parametrize("says", [128 / 125, 32 / 25])
def test_wrong_sampling_rate_in_the_header(night, says):
    d = Disturbance(start=60.0, drift=30e-6, says=says)
    m = clock.align(broken(night, d))
    assert m.same and m.ratio == pytest.approx(1 / says) and error(m, d, 160 * 30 - 60).max() < 2


def test_a_silent_reference(night):
    """The sleep lab pauses, and its clock is wrong after that."""
    d = Disturbance(breaks=[(2000.0, 89.8, 90.0)])
    m = clock.align([(b, a) for a, b in broken([(b, a) for a, b in night], d)])
    assert len(m.jumps) == 1 and m.jumps[0].who == "reference" and abs(m.jumps[0].silent - 90) < 2
    assert abs(m.jumps[0].size - 0.2) < 0.002


def test_upside_down(night):
    turned = [night[0], (night[1][0], Channel(-night[1][1].data, fake.RATE))]
    m = clock.align(turned)
    assert m.same and m.signs == (1, -1)


def test_another_night_is_refused(night):
    parts = fake.night(160, 4)[0]
    m = clock.align([(night[0][0], parts["device"]["HB_1"]), (night[1][0], parts["device"]["HB_2"])])
    assert not m.same and m.pieces == [] and "Not the same recording" in clock.in_words(m)


def test_no_signal_is_refused(night):
    still = Channel(np.zeros(len(night[0][0].data), np.float32), fake.RATE)
    assert not clock.align([(night[0][0], still)]).same


def test_there_and_back(night):
    d = Disturbance(start=12.0, drift=50e-6, breaks=[(2400.0, 40.5, 40.0)])
    m = clock.align(broken(night, d))
    t = np.arange(5.0, 4500, 7.0)
    back = m.to_device(m.to_reference(t))
    gap = (t > m.jumps[0].at - 45) & (t < m.jumps[0].at + 1)
    assert np.allclose(back[~gap], t[~gap], atol=1e-6)


def test_repair_brings_both_signals_together(night):
    d = Disturbance(start=2.0, drift=-120e-6, breaks=[(2500.0, 30.2, 30.0)])
    ref, dev = broken(night, d)[0]
    m = clock.align(broken(night, d))
    seconds = len(ref.data) / ref.rate
    fixed = clock.repair(dev, m, seconds)
    assert len(fixed.data) == len(ref.data) and np.isnan(fixed.data[: int(1.9 * 128)]).all()
    ok = np.isfinite(fixed.data) & (fixed.data != 0)
    assert np.corrcoef(fixed.data[ok], ref.data[ok])[0, 1] > 0.98
    n = min(len(dev.data), len(ref.data))
    assert np.corrcoef(dev.data[:n], ref.data[:n])[0, 1] < 0.1
    half = clock.repair(dev, m, seconds, 64)
    assert half.rate == 64 and len(half.data) == round(seconds * 64)


def test_the_words_for_people(night):
    text = clock.in_words(clock.align(broken(night, Disturbance(start=30.0, breaks=[(2000.0, 20.3, 20.0)]))))
    assert "started 30.000 s after" in text and "the device was silent for 20 s" in text and "+300 ms" in text


def test_simple_methods(night):
    """They work when the clock is simple, and they cannot follow a jump."""
    drift = Disturbance(drift=60e-6)
    line = baselines.one_line(broken(night, drift))
    assert line.same and error(line, drift, 4700, constant=False).max() < 1
    assert (
        np.median(error(baselines.one_shift(broken(night, Disturbance(start=1.5)), 1.5), Disturbance(start=1.5), 4700))
        < 1
    )
    jump = Disturbance(breaks=[(2400.0, 60.3, 60.0)])
    assert np.quantile(error(baselines.one_line(broken(night, jump)), jump, 4700), 0.95) > 50
    assert np.quantile(error(clock.align(broken(night, jump)), jump, 4700), 0.95) < 2


def test_fewest_lines():
    t = np.arange(200.0)
    y = np.where(t < 80, 0.1 * t, 20 - 0.05 * t) + np.random.default_rng(0).normal(0, 0.1, 200)
    assert clock.fewest_lines(t, y, np.full(200, 100.0), 30)[1:] == [80]
    assert clock.fewest_lines(t, 0.1 * t, np.full(200, 100.0), 30) == [0]
