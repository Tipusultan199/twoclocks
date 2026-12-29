# Data management plan (template)

For a study in which every night is recorded with a sleep lab (reference) and a headband (device), and scored by experts.
It shows how the parts of this repository fit into a quality system. Names and dates are filled in when a study starts.

## Who does what

| task | who | tool |
|---|---|---|
| agree on channels, rates, codes and limits | device team, algorithm team, site | [specs/](../specs/), [TRANSFER_SPEC.md](TRANSFER_SPEC.md) |
| record and upload within one working day | site | |
| check the delivery, answer the site | biosignal engineer | `twoclocks inspect`, `letters.md` |
| correct or repeat | site | |
| hand out nights under random codes, some of them twice | biosignal engineer | `twoclocks tasks` |
| score, second look | experts | [SCORING_GUIDE.md](SCORING_GUIDE.md) |
| compare the experts once a month, talk about differences | biosignal engineer, leading expert | `twoclocks scorers` ([example](SCORING_REPORT.md)) |
| watch enrollment, scoring and open questions | study team | `dashboard.html` |
| release a version of the data set | biosignal engineer, checked by a second person | `register.json` |
| use the data | algorithm team | Onda tables |

## The way of a night

1. **Arrival.** Files go into a folder that nobody can change. The SHA-256 of every file is stored in the register.
2. **Checks.** 18 checks run at once. The answer is *ready*, *question* or *stopped*, with one sentence for the site about what to do.
   This has to happen while the person and the device are still there. A headband with an exchanged electrode costs one night if it is found the next morning, and a whole study if it is found at the end.
3. **Repair.** Clock drift, clock jumps, wrong rates and turned signals are corrected automatically. The correction is stored next to the night, and the original stays as it was.
   Everything that needs knowledge about the body (left and right, unknown channels, a wrong unit) is asked, never guessed.
4. **Scores.** Each expert gets a folder with coded files and empty tables. The key stays with the study team. The answers are attached, checked and merged.
5. **Release.** A version of the data set is a folder with samples, two tables, the register and the version of the code. It never changes. A correction makes a new version.

## Private data

- No name, birth date or address in files, file names or headers. Check F2 stops such a file, and the message does not repeat what it found. The copy is deleted and the site sends a clean one.
- The list that connects codes with people stays at the site.
- Ages are stored in years. Dates of recordings are shown as months on the dashboard.
- Stopped nights are not stored in the data set.
- When a person withdraws, all files with their code are deleted, a new version is released, and users of old versions are told.

## What is stored with every night

SHA-256 of both recordings · version of the code (commit) and of the agreement · all findings with check number · the time map with every jump · quality of every channel for every 30 seconds · sleep stages.
With this record, a data set can be made again from the original files, bit by bit (there is a test for this).

## Changes

| change | what has to happen |
|---|---|
| a limit or a channel name in the agreement | new version of the agreement, the site signs it, old nights are checked again |
| a check or a method | code review, all tests, the study in [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md) again, a note about which released nights would change |
| a released data set | never; a new version instead |

## Rules of a quality system

This repository is not a medical device and not a certified process. It prepares for one: [REQUIREMENTS.md](REQUIREMENTS.md) links every requirement to a risk, to its tests and to its evidence,
as IEC 62304 and ISO 13485 ask for. What is missing for real use: a validated computer environment, training records, signatures, supplier control, and a formal risk analysis (ISO 14971).
