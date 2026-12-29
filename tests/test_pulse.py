"""The pulse as an independent witness of clock jumps."""

import numpy as np
import pytest
from scipy import signal

from twoclocks import pulse
from twoclocks.edf import Channel


def beats(seconds: float, rng: np.random.Generator) -> np.ndarray:
    """Moments of the heart beats: about 60 per minute, never quite regular."""
    n = int(1.3 * seconds)
    gap = 1.0 + 0.08 * np.sin(np.arange(n) / 4) + signal.lfilter([1], [1, -0.9], rng.normal(0, 0.015, n))
    return np.cumsum(gap)


def wave(at: np.ndarray, seconds: float, rate: int, width: float, rng: np.random.Generator) -> Channel:
    x = np.zeros(int(seconds * rate))
    np.add.at(x, np.round(at[(at > 0) & (at < seconds - 1)] * rate).astype(int), 1.0)
    t = np.arange(-4 * width, 6 * width, 1 / rate)
    shape = np.exp(-0.5 * (t / width) ** 2) + 0.35 * np.exp(-0.5 * ((t - 2.6 * width) / width) ** 2)
    x = np.convolve(x, shape, "same")
    return Channel((x + rng.normal(0, 0.08, len(x))).astype(np.float32), rate)


@pytest.mark.parametrize("jump", [-0.18, 0.09])
@pytest.mark.parametrize("sign", [1, -1])
def test_a_clock_jump_shows_in_the_pulse(jump, sign):
    rng = np.random.default_rng(8)
    seconds, place, drift = 5400.0, 2700.0, 6e-6
    heart = beats(seconds, rng)
    finger, forehead = heart + 0.22, heart + 0.09  # the pulse wave needs time, and more of it to the finger
    lab = finger + drift * finger + np.where(finger > place, jump, 0)
    a, b = wave(lab, seconds, 128, 0.11, rng), wave(forehead, seconds, 256, 0.08, rng)
    b.data *= sign
    a.data[int((place - 90) * 128) : int(place * 128)] = 0  # the pause that caused the jump
    t, late = pulse.lags(a, b)
    assert len(t) > 100
    got = pulse.step(t, late, place, 90)
    assert got["ms"] == pytest.approx(1000 * jump, abs=6)
    early = t < place - 90
    assert abs(pulse.step(t[early], late[early], 1400)["ms"]) < 6, "nothing happened there"
    assert pulse.step(t, late, 200) is None, "too close to the start"


def test_devices_without_a_pulse_sensor(site, spec):
    assert pulse.witness(site[0], spec, {"night": "night-01", "map": {"jumps": []}, "hours": 2.0}) == {
        "night": "night-01",
        "pulse": False,
    }
