"""Sleep stages from human experts: do they agree, do they belong to this night, and which epochs need a second look?"""

from __future__ import annotations

import numpy as np
from scipy import signal, stats

from .edf import Channel

EPOCH = 30  # seconds
STAGES = ("W", "N1", "N2", "N3", "REM")  # 0 to 4; everything else means: not scored
# sharpness from which scores and signals belong together; on the design nights: right 7.3 and more, wrong 5.5 at most
CLEAR = 6.3
BANDS = ((0.5, 4), (4, 8), (8, 12), (12, 16), (16, 30))  # Hz


def kappa(a: np.ndarray, b: np.ndarray) -> float:
    """Cohen's kappa: agreement beyond chance, on the epochs that both have scored."""
    ok = (a >= 0) & (a < 5) & (b >= 0) & (b < 5)
    if not ok.any():
        return float("nan")
    m = np.zeros((5, 5))
    np.add.at(m, (a[ok].astype(int), b[ok].astype(int)), 1)
    m /= m.sum()
    chance = m.sum(0) @ m.sum(1)
    return float((np.trace(m) - chance) / (1 - chance)) if chance < 1 else 1.0


def consensus(scores: np.ndarray) -> np.ndarray:
    """The stage that most experts gave (rows: experts). In a tie, the experts who agree best with all others decide."""
    n = len(scores)
    trust = np.array(
        [np.nanmean([np.mean(scores[i] == scores[j]) for j in range(n) if j != i] or [1]) for i in range(n)]
    )
    votes = np.stack([(scores == s).sum(0) + 1e-3 * trust @ (scores == s) for s in range(5)])
    return np.where((scores >= 0).any(0) & (scores < 5).any(0), votes.argmax(0), -1)


def signs_of_sleep(channels: list[Channel]) -> np.ndarray:
    """What changes with the sleep stage: log power in five bands for every epoch and channel, as ranks from -1 to 1."""
    out = []
    for c in channels:
        n = int(c.rate * EPOCH)
        x = np.nan_to_num(np.asarray(c.data, np.float32)[: len(c.data) // n * n].reshape(-1, n))
        f, p = signal.welch(x, c.rate, nperseg=int(4 * c.rate), axis=1)
        out += [np.log(p[:, (f >= a) & (f < b)].mean(1) + 1e-6) for a, b in BANDS]
    n = min(len(o) for o in out)
    return np.stack([2 * stats.rankdata(o[:n]) / n - 1 for o in out], 1)


def explained(stages: np.ndarray, signs: np.ndarray) -> float:
    """Which share of the changes in the signals goes together with the scores? Needs no knowledge of the coding."""
    names, group = np.unique(stages, return_inverse=True)
    if len(names) < 2 or len(stages) < 20:
        return 0.0
    count = np.bincount(group)
    mean = signs.mean(0)
    between = sum(count[g] * (signs[group == g].mean(0) - mean) ** 2 for g in range(len(names)))
    chance = (len(names) - 1) / (len(stages) - 1)
    share = np.mean(between / np.maximum(((signs - mean) ** 2).sum(0), 1e-9))
    return float((share - chance) / (1 - chance))


def place(stages: np.ndarray, signs: np.ndarray, most: int = 130) -> tuple[int, float]:
    """Where do the scores fit best, and how clear is it?

    -> epochs by which the score file is late; sharpness of the best place.

    Only the right night has a sharp best place, because only there every short awakening fits. The sharpness is the
    drop within three epochs, compared with the usual ups and downs of the same curve (see CLEAR).
    """
    fit = np.full(2 * most + 1, np.nan)
    for k in range(-most, most + 1):
        a, b = stages[max(0, k) :], signs[max(0, -k) :]
        n = min(len(a), len(b))
        if n >= 120:
            fit[k + most] = explained(a[:n], b[:n])
    if np.isnan(fit).all():
        return 0, 0.0
    drop = np.pad(fit[3:-3] - (fit[:-6] + fit[6:]) / 2, 3, constant_values=np.nan)
    best = int(np.nanargmax(fit))
    usual = np.nanstd(drop)
    return best - most, float(np.nan_to_num(drop[best]) / usual) if usual > 0 else 0.0


def third_opinion(first: np.ndarray, second: np.ndarray, computer: np.ndarray, ask: np.ndarray) -> np.ndarray:
    """Final stages when a second expert scores only some epochs (``ask``).

    The first expert's stage changes only if the second expert disagrees and the computer supports the second:
    a stage that no human gave is never used.
    """
    return np.where(ask & (second != first) & (second == computer), second, first)


def compare_files(
    files: dict[str, np.ndarray], most: int = 130, low: float = 0.4, better: float = 0.03
) -> dict[str, dict]:
    """Several score files of the same night: which one does not fit the others?

    -> per file: kappa with the others, and how late it is.
    """
    out = {}
    for name, mine in files.items():
        rest = consensus(np.stack([v for k, v in files.items() if k != name]))
        fit = {}
        for k in range(-most, most + 1):
            a, b = mine[max(0, k) :], rest[max(0, -k) :]
            n = min(len(a), len(b))
            if n >= 120:
                fit[k] = np.nan_to_num(kappa(a[:n], b[:n]))
        late = max(fit, key=fit.get, default=0)
        here, there = fit.get(0, 0.0), fit.get(late, 0.0)
        moved = there >= low and there > here + better
        word = "late or early" if moved else "fits" if here >= low else "does not fit"
        out[name] = {"kappa": here, "late": late if moved else 0, "kappa there": there, "word": word}
    return out
