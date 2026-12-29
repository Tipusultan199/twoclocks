"""The figures of the report.

Blue is TwoClocks, orange marks clock jumps or files as published, gray is everything else.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.lines import Line2D

INK, MUTED, GRID, AXIS, PALE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#9a9a9a"
BLUE, ORANGE = "#257de0", "#f47230"


def style() -> None:
    installed = {f.name for f in font_manager.fontManager.ttflist}
    font = next(
        (f for f in ("Segoe UI", "Helvetica Neue", "Arial", "Liberation Sans", "DejaVu Sans") if f in installed),
        "sans-serif",
    )
    strong = "semibold" if font in ("Segoe UI", "Helvetica Neue") else "bold"
    plt.rcParams.update({
        "figure.titleweight": strong,
        "font.family": font,
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "axes.axisbelow": True,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "xtick.minor.size": 0,
        "ytick.minor.size": 0,
        "axes.titlesize": 10.5,
        "axes.titleweight": strong,
        "axes.titlelocation": "left",
        "axes.titlepad": 8,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "savefig.dpi": 200,
        "figure.facecolor": "white",
        "lines.linewidth": 2,
        "lines.solid_capstyle": "round",
    })


def figure(width: float, height: float, title: str, subtitle: str, handles: list | None = None):
    """An empty figure with a band on top for the title, the subtitle and, if given, one legend row."""
    band = 0.78 if handles else 0.55  # inches
    whole = height + band
    fig = plt.figure(figsize=(width, whole), layout="constrained")
    fig.get_layout_engine().set(rect=(0.012, 0.02, 0.976, 1 - band / whole - 0.03), w_pad=0.05, h_pad=0.04)
    left = 0.14 / width
    fig.text(left, 1 - 0.12 / whole, title, fontsize=13, fontweight=plt.rcParams["figure.titleweight"], va="top")
    fig.text(left, 1 - 0.38 / whole, subtitle, fontsize=9.5, color=MUTED, va="top")
    if handles:
        fig.legend(
            handles=handles,
            loc="upper left",
            bbox_to_anchor=(left, 1 - 0.56 / whole),
            ncols=len(handles),
            borderaxespad=0,
            borderpad=0,
            handlelength=1.6,
            columnspacing=1.8,
        )
    return fig


def dot(color: str, label: str) -> Line2D:
    return Line2D([], [], color=color, label=label, marker="o", ls="", ms=8, mec="white", mew=1)


def line(color: str, label: str) -> Line2D:
    return Line2D([], [], color=color, label=label, lw=2)


def save(fig, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png")
    plt.close(fig)


def path_of(night: dict) -> tuple[np.ndarray, np.ndarray]:
    """The time map of a night as a line: hours, and how far the clocks are apart (ms). A gap at every jump."""
    x, y = [], []
    pieces = night["map"]["pieces"]
    jumps = {round(j["at"], 3) for j in night["map"]["jumps"]}
    for p in pieces:
        if x and round(p["start"], 3) in jumps:
            x += [np.nan]
            y += [np.nan]
        x += [p["start"] / 3600, p["stop"] / 3600]
        y += [1000 * p["shift"], 1000 * (p["shift"] + p["drift"] * (p["stop"] - p["start"]))]
    return np.array(x), np.array(y)


def one_night(night: dict, curve: np.ndarray, folder: Path) -> None:
    """The picture at the top of the README: what is wrong in one night, and what the repair changes."""
    e, jumps = night["excerpt"], night["map"]["jumps"]
    key = [
        line(PALE, "sleep lab (F3)"),
        line(ORANGE, "headband, as published"),
        line(BLUE, "headband, after TwoClocks"),
    ]
    fig = figure(
        9.6,
        3.3,
        f"One night, two devices, two clocks ({night['night']} of the public BOAS data)",
        "Both files have the same start time, but the clocks do not run in step.",
        key,
    )
    left, right = fig.subfigures(1, 2, width_ratios=(1, 1.12), wspace=0.03)
    ax = left.subplots()
    used = curve[curve[:, 3] > 0]
    ax.plot(used[:, 0] / 3600, 1000 * used[:, 1], ".", color=PALE, ms=4, alpha=0.5, mec="none")
    ax.plot(*path_of(night), color=INK, lw=1.6)
    pieces = night["map"]["pieces"]
    for j in jumps:
        after = next(p for p in pieces if abs(p["start"] - j["at"]) < 1e-3)["shift"]
        at, late = j["at"] / 3600, j["at"] / 3600 > 0.6 * night["hours"]
        ax.plot([at, at], [1000 * (after - j["size"]), 1000 * after], color=INK, lw=1, ls=(0, (2, 2)))
        # next to the end of the old line (late in the night: next to the start of the new one) there is always space
        ax.annotate(
            f"jump of {abs(j['size']) * 1000:.0f} ms",
            (at, 1000 * (after if late else after - j["size"])),
            xytext=(-7 if late else 7, 0),
            textcoords="offset points",
            ha="right" if late else "left",
            va="center",
            fontsize=9.5,
        )
    low, high = ax.get_ylim()
    ax.set_ylim(low - 0.12 * (high - low), high)
    ax.plot(e["at"] / 3600, low - 0.05 * (high - low), "^", color=MUTED, ms=6, clip_on=False)
    end = e["at"] / 3600 > 0.6 * night["hours"]
    ax.annotate(
        "shown on the right",
        (e["at"] / 3600, low - 0.05 * (high - low)),
        xytext=(-7 if end else 7, 0),
        textcoords="offset points",
        ha="right" if end else "left",
        va="center",
        fontsize=8.5,
        color=MUTED,
    )
    ax.set_title("How far the headband's clock is off (ms)")
    ax.set_xlabel("hours since the start")
    ax.set_xlim(0, night["hours"])
    axes = right.subplots(2, 1, sharex=True, sharey=True)
    t = np.arange(len(e["reference"])) / e["rate"]
    size = 1.12 * max(np.abs(e[k]).max() for k in ("reference", "as delivered", "repaired"))
    for ax, key, color, title in zip(
        axes,
        ("as delivered", "repaired"),
        (ORANGE, BLUE),
        (f"Four seconds at {e['at'] / 3600:.1f} h: files as published", "The same four seconds after TwoClocks"),
        strict=True,
    ):
        ax.plot(t, e["reference"], color=PALE, lw=1.6)
        ax.plot(t, e[key], color=color, lw=1.3)
        ax.set_title(title)
        ax.set_ylim(-size, size)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_xlim(0, t[-1])
    axes[1].set_xticks(range(5), ["0", "1", "2", "3", "4 s"])
    ax.set_xlim(0, 4)
    save(fig, folder, "night")


def all_clocks(nights: list[dict], folder: Path) -> None:
    rows = [n for n in nights if "map" in n]
    jump = [n for n in rows if n["map"]["jumps"]]
    fig = figure(
        8.6,
        3.7,
        f"The clocks drift apart in almost every night, and in {len(jump)} of {len(rows)} nights they jump",
        "Difference between headband and sleep lab in the published files, one line per night (ms)",
        [
            line(AXIS, f"no jump ({len(rows) - len(jump)} nights)"),
            line(ORANGE, f"at least one jump ({len(jump)} nights)"),
        ],
    )
    ax = fig.subplots()
    for n in sorted(rows, key=lambda n: len(n["map"]["jumps"])):
        ax.plot(
            *path_of(n),
            color=ORANGE if n["map"]["jumps"] else AXIS,
            lw=1.6 if n["map"]["jumps"] else 1.0,
            alpha=1 if n["map"]["jumps"] else 0.8,
        )
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_xlabel("hours since the start")
    ax.set_xlim(0, None)
    save(fig, folder, "clocks")


def errors(q1: dict, folder: Path, names: dict[str, str]) -> None:
    """One dot per night and method: the error that is not exceeded in 95 % of this night."""
    per, jump = q1["per night"], np.array(q1["per night"]["jump"])
    methods = [k for k in names if k in per]
    fig = figure(
        8.6,
        2.9,
        "What is left of the clock error",
        "Each dot is one night: 95 % of the night has a smaller error than this. Tested on electrodes that the method"
        " did not use.",
        [
            dot(PALE, "night without a jump"),
            dot(ORANGE, "night with a jump"),
            Line2D([], [], color=INK, marker="|", ls="", ms=11, mew=2.2, label="median night"),
        ],
    )
    ax, rng = fig.subplots(), np.random.default_rng(4)
    for i, m in enumerate(methods):
        v = np.array(per[m], float)
        y = i + rng.uniform(-0.2, 0.2, len(v))
        for group, color, z in ((~jump, PALE, 2), (jump, ORANGE, 3)):
            ax.scatter(v[group], y[group], s=30, color=color, edgecolor="white", linewidth=0.6, zorder=z, alpha=0.9)
        ax.plot(np.nanmedian(v), i, "|", color=INK, ms=26, mew=2.2, zorder=4)
        ax.text(
            1.01, i, f"{np.sum(v <= 10)} of {len(v)}", transform=ax.get_yaxis_transform(), va="center", fontsize=9.5
        )
    ax.text(1.01, -0.62, "10 ms or better", transform=ax.get_yaxis_transform(), va="bottom", fontsize=8.5, color=MUTED)
    ax.axvline(10, color=INK, lw=1, ls=(0, (4, 3)))
    ax.set_xscale("log")
    ax.set_xticks([1, 3, 10, 30, 100, 300], ["1", "3", "10", "30", "100", "300 ms"])
    ax.minorticks_off()
    ax.set_yticks(range(len(methods)), [names[m] for m in methods], color=INK)
    ax.set_ylim(len(methods) - 0.55, -0.6)
    ax.spines["left"].set_visible(False)
    ax.grid(False, axis="y")
    save(fig, folder, "errors")


def use(q7: dict, folder: Path) -> None:
    """Similarity of the two devices in every night, before and after."""
    fig = figure(
        8.6,
        3.6,
        "Why milliseconds matter",
        "Similarity of headband and sleep lab at the same moment of the files (1 = same signal). Each dot is one"
        " night.",
    )
    axes = fig.subplots(1, 3, sharex=True, sharey=True)
    for ax, (band, title) in zip(
        axes,
        (
            ("slow waves", "Slow waves, 0.5–4 Hz"),
            ("0.5 to 30 Hz", "Whole EEG, 0.5–30 Hz"),
            ("spindle band", "Sleep spindles, 11–16 Hz"),
        ),
        strict=True,
    ):
        v = q7["similarity"][band]
        a, b = (np.array(v["nights"][k], float) for k in ("as published", "repaired"))
        ax.plot([-1, 1], [-1, 1], color=AXIS, lw=1)
        ax.axvline(0, color=AXIS, lw=0.8)
        ax.scatter(a, b, s=30, color=BLUE, edgecolor="white", linewidth=0.6, alpha=0.9, zorder=3)
        ax.set_title(title)
        ax.text(
            0.97,
            0.05,
            f"median {v['as published']:.2f} → {v['repaired']:.2f}".replace("-", "−"),
            transform=ax.transAxes,
            ha="right",
            fontsize=9.5,
        )
        ax.set_xlabel("as published")
    low = min(-0.6, min(np.nanmin(q7["similarity"][b]["nights"]["as published"]) for b in q7["similarity"]) - 0.05)
    axes[0].set_xlim(low, 1.02)
    axes[0].set_ylim(0, 1.02)
    axes[0].set_ylabel("repaired")
    axes[0].text(low + 0.05, 0.94, "above the line: better", fontsize=8.5, color=MUTED, va="center")
    save(fig, folder, "use")


def budget(q8: dict, folder: Path) -> None:
    """Agreement with an unseen expert against the number of scored epochs."""
    place = {
        "computer alone": ("computer alone", 1, "center"),
        "one expert": ("one expert", 0, "right"),
        "one expert, second look at random epochs": ("a second one at random places instead", 0, "left"),
        "one expert, second look where the computer disagrees": (
            "one expert, and a second one only\nwhere a computer disagrees",
            1,
            "center",
        ),
        "two experts, a third decides": ("two experts, a third decides", 1, "center"),
        "three experts": ("three experts", 1, "center"),
    }
    fig = figure(
        8.6,
        3.5,
        "A second expert is needed only where a computer disagrees",
        f"Agreement (kappa) with an expert whose scores were not used, {q8['nights']} nights with five experts each;"
        " bars: 95 % interval",
    )
    ax = fig.subplots()
    for k, (text, end, side) in place.items():  # the label sits at the lower (0) or upper (1) end of the bar
        v = q8["table"][k]
        main = "disagrees" in k
        ax.plot([v["cost"]] * 2, v["ci"], color=BLUE if main else AXIS, lw=1.6, zorder=2)
        ax.scatter(
            v["cost"],
            v["kappa"],
            s=90 if main else 60,
            color=BLUE if main else PALE,
            edgecolor="white",
            linewidth=1,
            zorder=3,
        )
        ax.annotate(
            text,
            (v["cost"], v["ci"][end]),
            xytext=({"left": -3, "right": 3, "center": 0}[side], 5 if end else -5),
            textcoords="offset points",
            ha=side,
            va="bottom" if end else "top",
            fontsize=9.5,
            color=INK,
            fontweight=plt.rcParams["figure.titleweight"] if main else "normal",
        )
    ax.set_xlabel("epochs that people have to score, per epoch of the night")
    ax.set_ylabel("kappa")
    ax.set_xlim(-0.35, 3.35)
    ax.margins(y=0.12)
    save(fig, folder, "budget")


def pulse(p: dict, folder: Path) -> None:
    """Every clock jump twice: as the brain signals show it, and as the pulse shows it."""
    a, b = (np.array([j[k] for j in p["jumps"]]) for k in ("eeg", "pulse"))
    fig = figure(
        8.6,
        3.7,
        "The pulse shows the same clock jumps",
        "Two other sensors of the same devices: light at the forehead and at the finger. Each blue dot is one jump"
        " (ms).",
        [
            dot(BLUE, f"clock jump found in the EEG ({len(a)})"),
            dot(PALE, f"for comparison: a place without a jump ({len(p['quiet'])})"),
        ],
    )
    ax, rng = fig.subplots(), np.random.default_rng(4)
    low, high = min(a.min(), b.min(), -50) - 40, max(a.max(), b.max(), 50) + 40
    ax.plot([low, high], [low, high], color=AXIS, lw=1)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.axvline(0, color=AXIS, lw=0.8)
    ax.scatter(
        rng.uniform(-6, 6, len(p["quiet"])),
        p["quiet"],
        s=22,
        color=PALE,
        edgecolor="white",
        linewidth=0.5,
        alpha=0.8,
        zorder=2,
    )
    ax.scatter(a, b, s=46, color=BLUE, edgecolor="white", linewidth=0.8, zorder=3)
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    ax.set_xlabel("jump in the EEG")
    ax.set_ylabel("jump in the pulse")
    ax.text(
        low + 0.525 * (high - low),
        low + 0.555 * (high - low),
        "on this line: same size in both",
        fontsize=8.5,
        color=MUTED,
        ha="right",
        va="bottom",
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1},
    )
    if p["slipped"]:
        ax.text(
            0.985,
            0.05,
            f"not shown: {len(p['slipped'])} place where the search took the next heart beat"
            f" ({', '.join(j['night'] for j in p['slipped'])})",
            transform=ax.transAxes,
            ha="right",
            fontsize=8.5,
            color=MUTED,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
        )
    save(fig, folder, "pulse")


def draw(n: dict, run: Path, folder: Path) -> None:
    """All figures.

    The night of the first one is chosen by a rule: the largest jump of the clock that is smaller than half a second.
    """
    from .report import PLAIN, load

    style()
    nights = load(run)[0]
    jumps = {
        x["night"]: max(abs(j["size"]) for j in x["map"]["jumps"])
        for x in nights
        if x.get("map", {}).get("jumps") and x.get("excerpt")
    }
    best = max((k for k, v in jumps.items() if v < 0.5), key=jumps.get, default=None)
    if best:
        night = next(x for x in nights if x["night"] == best)
        one_night(night, np.load(run / f"{best}.npz")["curve"], folder)
    all_clocks(nights, folder)
    errors(n["q1"], folder, PLAIN)
    use(n["q7"], folder)
    if n.get("pulse", {}).get("jumps"):
        pulse(n["pulse"], folder)
    if "q8" in n:
        budget(n["q8"], folder)


if __name__ == "__main__":  # only the figures, from numbers that exist already
    import sys

    draw(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), Path(sys.argv[1]), Path(sys.argv[3]))
