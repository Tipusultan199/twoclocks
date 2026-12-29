"""docs/RESULTS.md and the table in README.md, written from the numbers.

The criteria are those of docs/ANALYSIS_PLAN.md.
"""

from __future__ import annotations

from .delivery import CHECKS


def share(a: int, b: int) -> str:
    return f"{a} of {b}" + (f" ({a / b:.0%})" if b else "")


def between(ci, form: str = ".0%") -> str:
    return f"{ci[0]:{form}} to {ci[1]:{form}}"


def verdicts(n: dict) -> list[tuple[str, str, str, bool]]:
    """Question, criterion that was fixed before the data were opened, what came out, and whether it is met."""
    q1, q2, q3, q5, q6 = (n[k] for k in ("q1", "q2", "q3", "q5", "q6"))
    ours, known = q1["table"]["TwoClocks"], q2["table"]["TwoClocks"]
    out = [
        (
            "Q1 published clocks",
            "at most 10 ms left in at least 95 % of the accepted nights",
            share(ours["within10"], q1["aligned"]),
            ours["within10"] >= 0.95 * q1["aligned"],
        ),
        (
            "Q2 known errors: found",
            "at least 95 % of the visible breaks",
            share(q2["found"], q2["visible"]),
            q2["found"] >= 0.95 * q2["visible"],
        ),
        (
            "Q2 known errors: false jumps",
            "at most 1 in 20 nights",
            f"{q2['false']} in {q2['nights']} nights",
            q2["false"] <= q2["nights"] / 20,
        ),
        (
            "Q2 known errors: accuracy",
            "at most 10 ms in at least 95 % of the nights",
            share(known["within10"], q2["nights"]),
            known["within10"] >= 0.95 * q2["nights"],
        ),
        ("Q3 wrong pairs", "none accepted", f"{q3['accepted']} of {q3['pairs']}", q3["accepted"] == 0),
    ]
    if "q4" in n:
        q4 = n["q4"]
        out.append((
            "Q4 four devices: aligned",
            "all pairs, without help",
            share(q4["aligned"], len(q4["pairs"])),
            q4["aligned"] == len(q4["pairs"]),
        ))
        out.append((
            "Q4 four devices: accuracy",
            "at most 5 ms from the experts' alignment in every pair",
            f"largest {q4['largest q95']:.1f} ms",
            q4["largest q95"] <= 5 and q4["compared"] == q4["aligned"],
        ))
    low = min(q5["faults"].items(), key=lambda kv: kv[1]["found"] / max(kv[1]["cases"], 1))
    many = sum(v["found"] >= 0.95 * v["cases"] for v in q5["faults"].values())
    out.append((
        "Q5 mistakes in deliveries",
        "each kind found in at least 95 % of the nights",
        f"{many} of {len(q5['faults'])} kinds; lowest: {low[0]}, {share(low[1]['found'], low[1]['cases'])}",
        many == len(q5["faults"]),
    ))
    out.append((
        "Q6 bad signals",
        "at least 80 % found, at most 2 % false",
        f"{q6['found of bad']:.1%} found, {q6['called bad of good']:.1%} false",
        q6["found of bad"] >= 0.8 and q6["called bad of good"] <= 0.02,
    ))
    if "q8" in n:
        a = n["q8"]["against two and a third"]
        cost = n["q8"]["table"]["one expert, second look where the computer disagrees"]["cost"]
        out.append((
            "Q8 budget for scoring",
            "not worse by more than 0.02 kappa than two experts and a third, cost below 1.5",
            f"{a['difference']:+.3f} ({between(a['ci'], '+.3f')}), cost {cost:.2f}",
            a["ci"][0] > -0.02 and cost < 1.5,
        ))
        m, o = n["q9"]["moved"], n["q9"]["other night"]
        out.append((
            "Q9 odd score files",
            "at least 90 % of moved and of exchanged files found",
            f"moved {share(*m)}, exchanged {share(*o)}",
            m[0] >= 0.9 * m[1] and o[0] >= 0.9 * o[1],
        ))
    failed = [k for k, v in n["q10"]["met"].items() if not v]
    out.append((
        "Q10 example of a device validation",
        "kappa at least 0.60; W, N2, N3, REM at least 70 % (lower ends of the intervals)",
        "all criteria met" if not failed else f"not met: {', '.join(failed)}",
        not failed,
    ))
    return out


def summary(n: dict) -> str:
    """The table in README.md."""
    q1, q2, q3, q5, q6, q7 = (n[k] for k in ("q1", "q2", "q3", "q5", "q6", "q7"))
    t, spindle = q1["table"], q7["similarity"]["spindle band"]
    kinds = [v["found"] / max(v["cases"], 1) for v in q5["faults"].values()]
    rows = [
        (
            "Two recordings of the same night with the same start time",
            (
                f"In a typical night (median), the clocks are up to **{t['as published']['q95']:.0f} ms** apart for 95"
                f" % of the time. In {q1['with jumps']} of {q1['aligned']} nights a clock jumps"
            ),
            (
                f"**{t['TwoClocks']['q95']:.1f} ms**, and 10 ms or better in {t['TwoClocks']['within10']} of"
                f" {q1['aligned']} nights (one straight line: {t['one line']['within10']})"
            ),
        ),
        (
            "Clock errors that I built in",
            f"{q2['visible']} breaks of 20 ms to 60 s, drift, wrong sampling rates",
            (
                f"**{q2['found']} of {q2['visible']}** breaks found, {q2['false'] or 'no'} false"
                f" {'alarm' if q2['false'] == 1 else 'alarms'} in {q2['nights']} nights"
            ),
        ),
        (
            "Recordings of different nights",
            f"{q3['pairs']} wrong pairs, {q3['same person']} of them from the same person",
            f"**{q3['accepted']}** accepted",
        ),
    ]
    if "q4" in n:
        q4 = n["q4"]
        rows.append((
            "Four other devices, ECG instead of EEG",
            "files without a common start time, some with a wrong sampling rate in the header",
            (
                f"**{q4['aligned']} of {len(q4['pairs'])}** aligned without help, at most {q4['largest q95']:.1f} ms"
                " away from the authors' own alignment"
            ),
        ))
    rows.append((
        "Mistakes in deliveries",
        f"{len(kinds)} kinds, from a broken upload to exchanged electrodes",
        f"each kind found in **{min(kinds):.0%} to {max(kinds):.0%}** of the nights",
    ))
    rows.append((
        "Bad signals, judged by the headband alone",
        "truth: does the sleep lab see the same signal?",
        f"**{q6['found of bad']:.0%}** found, {q6['called bad of good']:.1%} false alarms",
    ))
    rows.append((
        "Similarity of both devices in the band of sleep spindles",
        f"{spindle['as published']:.2f} in the published files".replace("-", "−"),
        f"**{spindle['repaired']:.2f}** after the repair",
    ))
    if "q8" in n:
        b = n["q8"]["table"]
        a, c = b["two experts, a third decides"], b["one expert, second look where the computer disagrees"]
        rows.append((
            "Money for expert scoring",
            f"two experts and a third: kappa {a['kappa']:.2f} for {a['cost']:.1f} scored epochs per epoch",
            f"kappa **{c['kappa']:.2f}** for **{c['cost']:.1f}**: a second expert only where a computer disagrees",
        ))
    return "\n".join([
        "| | the files as published, or the task | TwoClocks |",
        "|---|---|---|",
        *(f"| {a} | {b} | {c} |" for a, b, c in rows),
    ])


def results(n: dict, rehearsal: bool = False) -> str:
    q1, q2, q3, q5, q6, q7 = (n[k] for k in ("q1", "q2", "q3", "q5", "q6", "q7"))
    out = ["# Results", "", "<!-- Written by `twoclocks report`. All numbers are also in results.json. -->", ""]
    if rehearsal:
        out += ["**Rehearsal on the design data. These numbers are not results.**", ""]
    out += [
        "The questions, criteria and data are those of the [analysis plan](ANALYSIS_PLAN.md), which was fixed before"
        f" these recordings were opened. {q1['nights']} nights ({n['hours']:.0f} hours) from two devices, intervals"
        " from 10,000 random draws of people."
        + (f" The nights were processed with version {n['about']['code']} of the code." if n.get("about") else ""),
        "",
    ]
    v = verdicts(n)
    out += [
        f"## {sum(x[3] for x in v)} of {len(v)} criteria are met",
        "",
        "| question | criterion | result | |",
        "|---|---|---|---|",
    ]
    out += [f"| {a} | {b} | {c} | {'met' if d else '**not met**'} |" for a, b, c, d in v]
    if n.get("about", {}).get("corrected"):
        out += [
            "",
            "**Corrected after the first evaluation:** "
            + " ".join(n["about"]["corrected"])
            + " The methods were not changed. The first numbers are in the"
            " [plan](ANALYSIS_PLAN.md#changes-after-the-plan).",
        ]

    names = {
        "as published": "files as published",
        "one shift": "best single shift",
        "one line": "one straight line (Luna's method)",
        "TwoClocks": "TwoClocks",
    }
    out += [
        "",
        "## Q1. How far apart are the clocks?",
        "",
        "![Clock difference of all nights](figures/clocks.png)",
        "",
        "![Error per night and method](figures/errors.png)",
        "",
    ]
    out += [
        (
            f"Medians over {q1['aligned']} nights, in milliseconds. The map comes from one side of the head and is"
            " tested on the other side."
        ),
        "",
        (
            "| | middle error | 95 % of the night | worst night | nights with 10 ms or better | time with more than 20"
            " ms |"
        ),
        "|---|---|---|---|---|---|",
    ]
    for k, name in names.items():
        t = q1["table"][k]
        out.append(
            f"| {name} | {t['median']:.1f} | {t['q95']:.1f} | {t['worst']:.0f} | {share(t['within10'], q1['aligned'])}"
            f" | {t['over20']:.0%} |"
        )
    a, b = q1["table"]["one line"], q1["table"]["TwoClocks"]
    out += [
        "",
        f"In the {q1['aligned'] - q1['with jumps']} nights without a jump, one straight line leaves"
        f" {a['q95 without jumps']:.1f} ms (median of the 95 % errors) and TwoClocks {b['q95 without jumps']:.1f} ms."
        + (
            f" In the {q1['with jumps']} nights with a jump it is {a['q95 with jumps']:.0f} ms against"
            f" {b['q95 with jumps']:.1f} ms. So a straight line is good enough as long as nothing happens; the"
            " difference is made by the nights in which a clock jumps or bends."
            if q1["with jumps"]
            else ""
        ),
        "",
    ]
    if q1["untested"]:
        out += [
            (
                f"{len(q1['untested'])} nights ({', '.join(q1['untested'])}) have a time map but no test: one of the"
                " two electrodes of the headband had no contact, so there is no other side of the head. For all"
                " methods they count as nights that did not reach 10 ms."
            ),
            "",
        ]
    if q1["jumps"]:
        out += [
            "Every jump that was found. Left and right are the sizes that each side of the head shows on its own:",
            "",
            "| night | at hour | jump (ms) | left | right | what happened there |",
            "|---|---|---|---|---|---|",
        ]
        for j in q1["jumps"]:
            why = {
                "reference": f"the sleep lab's recording paused for {j['silent']:.0f} s",
                "device": f"the headband was silent for {j['silent']:.0f} s",
            }.get(j["who"], "nothing to see in the files")
            out.append(
                f"| {j['night']} | {j['hour']:.2f} | {j['ms']:+.0f} | "
                + " | ".join("not seen" if j[s] is None else f"{j[s]:+.0f}" for s in ("left", "right"))
                + f" | {why} |"
            )
        out.append("")

    if n.get("pulse", {}).get("jumps"):
        p = n["pulse"]
        out += [
            "### An independent witness: the pulse",
            "",
            (
                "*Added after the plan, without a criterion. Its settings were fixed on the design nights before the"
                " test nights were opened.*"
            ),
            "",
            "![Jumps in the EEG and in the pulse](figures/pulse.png)",
            "",
        ]
        out += [
            "Both devices also measure the pulse, with light at the forehead and at the finger. This needs no"
            f" electrode and no brain signal. For {len(p['jumps'])} of the {len(q1['jumps'])} jumps, both pulse sensors"
            f" exist and have a usable signal before and after it. In {share(p['same direction'], len(p['jumps']))} of"
            f" them the pulse waves jump in the same direction as the EEG. The size differs by {p['difference']:.0f} ms"
            f" (median); on average the clock jumps by {p['mean eeg']:+.0f} ms in the EEG and by {p['mean pulse']:+.0f}"
            " ms in the pulse."
            + "".join(
                f" In one more place ({j['night']}, hour {j['hour']:.2f}) the search took the neighbouring heart beat,"
                f" about a second away ({j['pulse']:+.0f} ms), so this place says nothing."
                for j in p["slipped"]
            )
            + (
                f" At {len(p['quiet'])} places without a clock jump, the pulse changes by {p['quiet size']:.0f} ms"
                " (median): the time from the heart to the finger depends on the position of the body, so the pulse"
                " can confirm a jump, but it cannot measure it as well as the EEG."
                if p["quiet"]
                else ""
            ),
            "",
        ]

    out += [
        "## Q2. Clock errors that are known exactly",
        "",
        (
            f"{q2['breaks']} breaks were built into {q2['nights']} nights. {q2['visible']} of them have enough signal"
            f" on both sides to be seen, {q2['found without trace'][1]} without any trace in the file. Found:"
            f" {share(q2['found'], q2['visible'])}, without a trace: {share(*q2['found without trace'])}."
        ),
    ]
    if q2["late"] is not None:
        out.append(
            f"The place is off by {q2['late']:.1f} s and the size by {q2['wrong ms']:.1f} ms (medians). The smallest of"
            f" them changed the clock by {1000 * q2['smallest']:.0f} ms."
        )
    out += ["", "| | nights with 10 ms or better | middle night (95 % error) | no answer |", "|---|---|---|---|"]
    for k, t in q2["table"].items():
        size = (
            ""
            if t["median q95"] is None
            else f"{t['median q95']:.1f} ms" if t["median q95"] < 1000 else f"{t['median q95'] / 1000:.0f} s"
        )
        out.append(f"| {names[k]} | {share(t['within10'], q2['nights'])} | {size} | {t['refused']} |")
    out += [
        "",
        (
            "The two simple methods got the true start for free. They were not made for breaks or wrong sampling rates;"
            " this table shows why a tool that says nothing about them is a risk."
        ),
        "",
    ]
    if q2["missed"]:
        out += ["Missed: " + ", ".join(f"{1000 * j['size']:+.0f} ms" for j in q2["missed"]) + ".", ""]

    out += [
        "## Q3. Recordings that do not belong together",
        "",
        f"{q3['pairs']} pairs of a headband and a sleep lab recording from different nights, {q3['same person']} of"
        f" them from the same person: {q3['accepted']} accepted."
        + (f" With 95 % confidence, the true rate is below {q3['upper']:.1%}." if q3["upper"] else "")
        + (
            f" Real pairs that were refused: {', '.join(q3['own refused'])}."
            if q3["own refused"]
            else " None of the real pairs was refused."
        ),
        "",
    ]

    if "q4" in n:
        q4 = n["q4"]
        out += [
            "## Q4. Other devices, another signal",
            "",
            (
                f"ECG of four devices from {len({p['person'] for p in q4['pairs']})} people. {q4['aligned']} of"
                f" {len(q4['pairs'])} pairs were aligned without any time stamp. Compared with the alignment that the"
                " authors made and published:"
            ),
            "",
            (
                "| person | device | true rate / rate in the header | drift (ppm) | constant (ms) | 95 % of the"
                " recording (ms) |"
            ),
            "|---|---|---|---|---|---|",
        ]
        for p in q4["pairs"]:
            if p["same"] and p["expert"]:
                e = p["against expert"]
                drift = (
                    f"{p['drift'][0]:.0f}"
                    if len(p["drift"]) == 1
                    else f"{min(p['drift']):.0f} to {max(p['drift']):.0f}"
                )
                out.append(
                    f"| {p['person']} | {p['device']} | {p['ratio']:g} | {drift} | {e['constant']:+.1f} |"
                    f" {e['q95']:.1f} |"
                )
            else:
                out.append(
                    f"| {p['person']} | {p['device']} | | | |"
                    f" {'not aligned' if not p['same'] else 'no expert alignment'} |"
                )
        out += [
            "",
            "The constant comes from the different places of the electrodes."
            + (
                f" The header of the NeXus file states a wrong sampling rate for {len(q4['wrong rates'])} of the people"
                f" ({', '.join(q4['wrong rates'])}); it was found and corrected automatically."
                if q4["wrong rates"]
                else ""
            ),
            (
                f"Loops over three devices, which must add up to zero: {q4['loops']} loops, 95 % error"
                f" {q4['loops q95 median']:.1f} ms in the middle loop and {q4['loops q95 largest']:.1f} ms in the"
                " worst."
            ),
            "",
        ]

    out += [
        "## Q5. Mistakes in deliveries",
        "",
        "| mistake that was built in | check | found | what the site reads |",
        "|---|---|---|---|",
    ]
    for k, f in q5["faults"].items():
        out.append(f"| {k} | {f['check']} | {share(f['found'], f['cases'])} | {f['message']} |")
    out += [
        "",
        f"The untouched nights: {q5['nights with messages']} of {q1['nights']} have at least one message.",
        "",
        "| check | messages | what must be true |",
        "|---|---|---|",
    ]
    out += [f"| {c} | {k} | {CHECKS[c][1]} |" for c, k in q5["count"].items()]
    out += [
        "",
        "What stands behind these messages, and which of them are wrong, is in [FINDINGS.md](FINDINGS.md).",
        "",
        "<details><summary>All messages about the untouched nights</summary>",
        "",
        "| night | check | where | message |",
        "|---|---|---|---|",
    ]
    out += [f"| {m['night']} | {m['check']} | {m['where']} | {m['what']} |" for m in q5["messages"]]
    out += ["", "</details>", ""]

    out += [
        "## Q6. Does the headband alone know when its signal is bad?",
        "",
        (
            f"Of {q6['bad epochs']:,} bad epochs (the sleep lab sees another signal), {q6['found of bad']:.1%} are"
            f" found ({between(q6['found of bad ci'], '.1%')}). Of {q6['good epochs']:,} good epochs,"
            f" {q6['called bad of good']:.2%} are called bad ({between(q6['called bad of good ci'], '.2%')}). Without"
            f" the silent epochs, which are easy, {q6['found of bad, not silent']:.0%} of the bad ones are found."
        ),
        "",
    ]

    s = q7["similarity"]
    out += [
        "## Q7. Does it matter for somebody who uses the data?",
        "",
        "![Similarity before and after](figures/use.png)",
        "",
        f"Similarity of headband and sleep lab at the same moment of the files, medians over {q7['nights']} nights:",
        "",
        "| band | as published | repaired | gain, 95 % interval | epochs above 0.5, before and after |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {k} | {x['as published']:.2f} | {x['repaired']:.2f} | {between(x['gain ci'], '.2f')} |"
        f" {x['as published over half']:.0%} and {x['repaired over half']:.0%} |"
        for k, x in s.items()
    ]
    m = q7["model"]
    out += [
        "",
        (
            f"A linear model that predicts the sleep lab's F3 and F4 from the headband explains {m['published']:.1%} of"
            f" the signal of an unseen person if it was trained on the published files, and {m['repaired']:.1%} if it"
            f" was trained on the repaired files (gain {100 * m['gain']:.1f} points, {100 * m['gain ci'][0]:.1f} to"
            f" {100 * m['gain ci'][1]:.1f}; better in {m['better']} of {q7['nights']} nights). Both were tested on"
            " repaired nights."
        ),
        "",
    ]

    if "q8" in n:
        q8, q9 = n["q8"], n["q9"]
        out += [
            "## Q8. How should a budget for scoring be spent?",
            "",
            "![Agreement against cost](figures/budget.png)",
            "",
            (
                f"{q8['nights']} nights with five experts each. Quality is the agreement with an expert whose scores"
                " were not used."
            ),
            "",
            "| way of scoring | scored epochs per epoch | kappa | 95 % interval |",
            "|---|---|---|---|",
        ]
        out += [
            f"| {k} | {x['cost']:.2f} | {x['kappa']:.3f} | {between(x['ci'], '.3f')} |" for k, x in q8["table"].items()
        ]
        out += ["", "Differences in kappa, second look where the computer disagrees minus the other way:", ""]
        out += [
            f"- {k}: {q8[k]['difference']:+.3f} ({between(q8[k]['ci'], '+.3f')})"
            for k in ("against one", "against random places", "against two and a third", "against three")
        ]
        out += [
            "",
            (
                "Keep in mind: the computer program (SimpleSleepNet) learned from other nights of the same five"
                " experts, so it knows what they agree on, and it was made for these recordings. This is also why it"
                " agrees better with an unseen expert than a single expert does. With new experts or a new device it"
                " will disagree more often, and the second look will cost more."
            ),
            "",
        ]
        out += [
            "## Q9. Odd score files",
            "",
            (
                "Files that were moved by 2 to 40 epochs: found with the exact number of epochs in"
                f" {share(*q9['moved'])}, noticed in {q9['moved noticed']}. Files of another night: found in"
                f" {share(*q9['other night'])}."
            ),
            "",
            f"Of the {q9['files']} untouched files, {len(q9['odd'])} do not fit the other four:",
            "",
        ]
        if q9["odd"]:
            out += ["| night | file | kappa with the others | what it looks like |", "|---|---|---|---|"]
            out += [
                f"| {o['night']} | {o['file']} | {o['kappa']:.2f} | {o['word']}"
                + (f", {o['late']:+d} epochs" if o["late"] else "")
                + " |"
                for o in q9["odd"]
            ]
            out += [""]

    out += ["## Q10. Example of a device validation", "", "See [VALIDATION.md](VALIDATION.md).", ""]
    return "\n".join(out)
