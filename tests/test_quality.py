import numpy as np

from twoclocks import fake, quality
from twoclocks.edf import Channel


def test_every_word():
    rng = np.random.default_rng(1)
    rate, n = 256, 256 * 30
    eeg = fake.brain(np.full(7, 2), rng)
    eeg = np.interp(np.arange(7 * n) / rate, np.arange(len(eeg)) / fake.RATE, eeg)
    parts = eeg.reshape(7, n).copy()
    t = np.arange(n) / rate
    parts[1, n // 2 :] = 3.0  # silent
    parts[2][np.arange(n) % 256 < 5] = 800  # hits the end of the range once per second
    parts[3] *= 0.02  # too weak
    parts[4] *= 7  # too strong
    parts[5] += 60 * np.sin(2 * np.pi * 50 * t)
    parts[6] = rng.normal(0, 60, n)  # an electrode in the air
    words = quality.judge(Channel(parts.ravel().astype(np.float32), rate, "uV", (-800.0, 800.0)))
    assert (
        [quality.WORDS[w] for w in words]
        == ["good", "silent", "clipped", "too weak", "too strong", "mains hum", "noisy"]
    )


def test_holes_count_as_silent_and_all_stages_are_good():
    rng = np.random.default_rng(2)
    x = np.concatenate([fake.brain(np.full(4, k), rng) for k in range(5)]).astype(np.float32)
    assert (quality.judge(Channel(x, fake.RATE)) == 0).all()
    x[: 30 * fake.RATE] = np.nan
    assert quality.judge(Channel(x, fake.RATE))[0] == 1


def test_the_limits_can_be_changed():
    x = Channel(fake.brain(np.full(3, 1), np.random.default_rng(3)), fake.RATE)
    assert (quality.judge(x, {"too weak": 1000.0}) == quality.WORDS.index("too weak")).all()
