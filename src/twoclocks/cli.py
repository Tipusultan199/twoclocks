"""Command line: ``twoclocks <command>``. Every command explains itself with --help."""

from __future__ import annotations

import argparse
import os
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    # one night per process is faster than many threads per night
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(key, "1")
    parser = argparse.ArgumentParser(
        prog="twoclocks",
        description=(
            "Two devices record the same night. TwoClocks brings them onto one clock, checks what a site delivers, and"
            " says when it cannot."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)
    cores = max(1, min(8, (os.cpu_count() or 2) // 2))

    p = commands.add_parser("align", help="find the time map between two EDF files")
    p.add_argument("reference", type=Path)
    p.add_argument("device", type=Path)
    p.add_argument(
        "--pair",
        nargs=2,
        action="append",
        required=True,
        metavar=("REFERENCE_CHANNEL", "DEVICE_CHANNEL"),
        help="channels that see the same signal; can be given several times",
    )
    p.add_argument(
        "--save", type=Path, help="write the device's channels on the clock of the reference into this EDF file"
    )

    p = commands.add_parser("inspect", help="check delivered nights and write what the site has to do")
    p.add_argument("folder", type=Path)
    p.add_argument("nights", nargs="*", help="names of the nights; all nights in the list of people if none is given")
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument(
        "--out",
        type=Path,
        default=Path("curated"),
        help="the curated data set (Onda format), the register and the dashboard",
    )
    p.add_argument("--workers", type=int, default=cores)

    p = commands.add_parser(
        "demo", help="write twelve made-up nights, check them and build the dashboard; needs no download"
    )
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument("--out", type=Path, default=Path("demo"))
    p.add_argument("--workers", type=int, default=min(4, cores))

    p = commands.add_parser("tasks", help="hand out nights to experts under random codes, some of them twice")
    p.add_argument("folder", type=Path)
    p.add_argument("nights", nargs="*", help="names of the nights; all nights in the list of people if none is given")
    p.add_argument("--experts", nargs="+", required=True)
    p.add_argument(
        "--repeat", type=int, default=25, help="one of so many nights also goes to a second expert, who is not told"
    )
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument(
        "--out",
        type=Path,
        default=Path("tasks"),
        help="one folder for every expert, and key.csv, which stays with the study team",
    )

    p = commands.add_parser("scorers", help="compare experts who scored the same nights")
    p.add_argument(
        "table",
        type=Path,
        nargs="?",
        help="CSV with the columns night, scorer, epoch (from 0), stage; or the folder that ``tasks`` made",
    )
    p.add_argument(
        "--dreem", choices=("dodh", "dodo"), help="use the public Dreem scores instead (five experts, 25 or 55 nights)"
    )
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("SCORING_REPORT.md"))

    p = commands.add_parser("study", help="run the experiments of docs/ANALYSIS_PLAN.md")
    p.add_argument("--config", type=Path, default=Path("configs/main.yaml"))
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("runs/main"))
    p.add_argument("--part", choices=("design", "test"), default="test")
    p.add_argument("--workers", type=int, default=cores)

    p = commands.add_parser(
        "pulse", help="after a study: do the pulse sensors of both devices show the same clock jumps?"
    )
    p.add_argument("--run", type=Path, default=Path("runs/main/test"))
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument("--workers", type=int, default=cores)

    p = commands.add_parser("report", help="write tables and figures from a finished study")
    p.add_argument("--run", type=Path, default=Path("runs/main/test"))
    p.add_argument("--out", type=Path, default=Path("docs"))

    p = commands.add_parser("docs", help="write docs/TRANSFER_SPEC.md from the agreement file and the checks")
    p.add_argument("--spec", type=Path, default=Path("specs/boas.yaml"))
    p.add_argument("--out", type=Path, default=Path("docs/TRANSFER_SPEC.md"))

    a = parser.parse_args(argv)
    if a.command == "align":
        from . import clock, edf

        pairs = [(edf.read(a.reference, [r]).channels[r], edf.read(a.device, [d]).channels[d]) for r, d in a.pair]
        m = clock.align(pairs)
        print(clock.in_words(m))
        if a.save and m.same:
            rec, seconds = edf.read(a.device), len(pairs[0][0].data) / pairs[0][0].rate
            rec.channels = {k: clock.repair(c, m, seconds) for k, c in rec.channels.items()}
            rec.start = edf.header(a.reference).start
            edf.write(a.save, rec)
            print(f"Saved: {a.save}")
    elif a.command == "inspect":
        from . import pipeline

        pipeline.curate(a.folder, a.spec, a.nights, a.out, a.workers)
    elif a.command == "demo":
        import yaml

        from . import delivery, fake, pipeline

        spec = fake.agreement(delivery.load_spec(a.spec))
        print("Writing twelve made-up nights ...")
        fake.site(a.out / "site", spec)
        (a.out / "agreement.yaml").write_text(
            yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
        pipeline.curate(a.out / "site", a.out / "agreement.yaml", [], a.out / "curated", a.workers)
        print(f"Now open {a.out / 'curated' / 'dashboard.html'} in a browser.")
    elif a.command == "tasks":
        from . import delivery, pipeline, tasks

        spec = delivery.load_spec(a.spec)
        rows = tasks.assign(a.nights or pipeline.all_names(a.folder, spec), a.experts, a.repeat, a.seed)
        tasks.hand_out(a.folder, spec, rows, a.out)
        print(
            f"{len(rows)} tasks for {len(a.experts)} experts in {a.out}. Please keep {a.out / tasks.KEY}: only this"
            " file knows which task is which night."
        )
    elif a.command == "scorers":
        from . import scorers, sources, tasks

        if a.dreem:
            nights = {
                n[:8]: {f"expert {k + 1}": v for k, v in enumerate(y)}
                for n, (y, _) in sources.dreem_scores(a.data / "dreem", a.dreem).items()
            }
            title = f"public Dreem scores ({'DOD-H, healthy people' if a.dreem == 'dodh' else 'DOD-O, patients'})"
            about = [
                (
                    "An example of the report that keeps a scoring program honest. Data: [Dreem"
                    " scores](https://github.com/Dreem-Organization/dreem-learning-evaluation) (MIT licence)."
                ),
                (
                    "It says nothing about the quality of these experts:"
                    " they did not score by the rules of my guide, and nobody corrected them."
                ),
            ]
        elif a.table and a.table.is_dir():
            nights, progress = tasks.collect(a.table)
            title = a.table.name
            finished = ", ".join(f"{k} {done} of {every}" for k, (done, every) in progress.items())
            about = [f"Finished tasks: {finished}."]
        elif a.table:
            nights, title, about = scorers.read(a.table), a.table.stem, []
        else:
            parser.error("give a table or a folder with tasks, or --dreem dodh")
        print(*about, sep="\n")
        try:
            a.out.write_text(
                scorers.document(scorers.compare(nights), title, about, scorers.entry(nights)),
                encoding="utf-8",
                newline="\n",
            )
        except ValueError as problem:
            parser.exit(1, f"No report: {problem}.\n")
        print(f"Written: {a.out}")
    elif a.command == "study":
        from . import study

        study.run(a.config, a.data, a.out, a.part, a.workers)
    elif a.command == "pulse":
        from . import delivery, pulse

        rows = pulse.run(a.run, a.data / "boas", delivery.load_spec(a.spec), a.workers)
        print(
            f"Written: {a.run / 'pulse.json'} ({sum(r['pulse'] for r in rows)} of {len(rows)} nights have both pulse"
            " sensors)"
        )
    elif a.command == "report":
        from . import report

        report.write(a.run, a.out)
    elif a.command == "docs":
        from . import delivery

        a.out.write_text(delivery.describe(delivery.load_spec(a.spec)), encoding="utf-8", newline="\n")
        print(f"Written: {a.out}")


if __name__ == "__main__":
    main()
