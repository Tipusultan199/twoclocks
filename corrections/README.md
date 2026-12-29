# Clock corrections for BOAS

[BOAS](https://openneuro.org/datasets/ds005555) holds 128 nights that were recorded by a sleep lab and by a headband at the same time. For sleep stages its files are fine as they are.
If you need the two devices together to the millisecond, for example to compare spindles or to train a model on one device with the signals of the other, use this table.

**[boas_ds005555_v1.1.3.tsv](boas_ds005555_v1.1.3.tsv)** has one line for every stretch in which the headband's clock runs straight:

| column | meaning |
|---|---|
| `night`, `rate` | name of the night, and true samples per second of the headband |
| `start_s`, `stop_s` | the stretch, in seconds of the headband's file (sample number / rate) |
| `shift_ms`, `drift_ppm` | sleep lab time = headband time + shift + drift × (headband time − start) |
| `jump_ms` | how far the clock jumped at the start of this stretch, if it did |
| `silent`, `silent_s` | which recording paused there, and for how long |

```python
import csv

import numpy as np


def lab_time(table, night, samples):
    """Sample numbers of a headband file -> seconds in the sleep lab's file."""
    samples = np.asarray(samples)
    out = np.full(samples.shape, np.nan)
    with open(table, newline="") as f:
        for p in csv.DictReader(f, delimiter="\t"):
            if p["night"] == night:
                rate, start, stop, shift, drift = (float(p[k]) for k in ("rate", "start_s", "stop_s", "shift_ms", "drift_ppm"))
                t = samples / rate
                now = (t >= start) & (t < stop)
                out[now] = t[now] + shift / 1e3 + drift / 1e6 * (t[now] - start)
    return out
```

Cut the recordings at the jumps before you filter them. To get a repaired EDF file instead, run
`twoclocks align PSG.edf HEADBAND.edf --pair PSG_F3 HB_1 --pair PSG_F4 HB_2 --save REPAIRED.edf`.

**Does it work?** I tried it with nothing but the table and the code above. The similarity of F3 and the left headband channel in the band of sleep spindles (11 to 16 Hz, median of all half minutes) rises
from −0.25 to 0.84 in sub-66, from 0.35 to 0.84 in sub-2, and from −0.03 to 0.90 in sub-120.

**How sure is it?** The map was made from both sides of the head. Tests with one side against the other, and with errors that I built in myself, are in [RESULTS.md](../docs/RESULTS.md) (Q1 and Q2).
Jumps below 10 ms are not in the table (5 ms if a device was silent), because brain waves that travel across the head make differences of this size, too.

Like BOAS, this table is free of any rights ([CC0](https://creativecommons.org/publicdomain/zero/1.0/)). The table is my work, not that of the BOAS authors.
