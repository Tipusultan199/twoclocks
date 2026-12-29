"""The program at a glance: one page that needs no server. It can be mailed, and it opens in every browser."""

from __future__ import annotations

import json
from importlib.resources import files

import numpy as np

from . import quality, scores


def small(row: dict) -> dict:
    """What the page needs of one night."""
    out = {
        "night": row["night"],
        "status": row["status"],
        "scored": row["scored"],
        "month": row["start"][:7],
        "findings": row["findings"],
        "files": {k: v[:12] for k, v in row["files"].items()},
        "record": row["record"],
    }
    if "map" in row:
        good = {c: round(float(np.mean(np.array(list(w)) == "0")), 3) for c, w in row["quality"].items()}
        out |= {
            "hours": round(row["hours"], 3),
            "clock": row["clock"],
            "curve": [[round(a, 3), round(b, 1)] for a, b in row["curve"]],
            "line": row["line"],
            "quality": row["quality"],
            "good": good,
            "stages": row["stages"],
            "excerpt": row["excerpt"],
        }
        out["jumps"] = [
            [round(j["at"] / 3600, 4), round(j["size"] * 1000, 1), round(j["silent"]), j["who"]]
            for j in row["map"]["jumps"]
        ]
    return out


def page(rows: list[dict], spec: dict) -> str:
    data = {
        "name": spec["name"],
        "purpose": spec["purpose"],
        "planned": spec.get("planned"),
        "devices": [spec["reference"]["device"], spec["device"]["device"]],
        "pairs": spec["pairs"],
        "words": quality.WORDS,
        "stages": scores.STAGES,
        "nights": [small(r) for r in rows],
    }
    text = json.dumps(data, separators=(",", ":"), default=float).replace("</", "<\\/")
    return files(__package__).joinpath("page.html").read_text(encoding="utf-8").replace("/*DATA*/", text)
