from datetime import datetime

import numpy as np
import pytest

from twoclocks import edf
from twoclocks.edf import Channel, Recording


def example(rng, seconds=20):
    a = Channel(rng.normal(0, 30, 256 * seconds).astype(np.float32), 256, "uV", (-500.0, 500.0))
    b = Channel(rng.normal(0, 1, 32 * seconds).astype(np.float32), 32, "g", (-10.0, 10.0))
    return Recording({"EEG F3": a, "MOVE": b}, datetime(2030, 1, 7, 22, 30))


def test_what_is_written_can_be_read_again(tmp_path):
    rec = example(np.random.default_rng(0))
    edf.write(tmp_path / "a.edf", rec)
    back = edf.read(tmp_path / "a.edf")
    assert list(back.channels) == ["EEG F3", "MOVE"] and back.start == rec.start and back.seconds == 20
    for k, c in rec.channels.items():
        step = (c.limits[1] - c.limits[0]) / 65535
        assert back.channels[k].rate == c.rate and back.channels[k].unit == c.unit
        assert np.abs(back.channels[k].data - c.data).max() <= step
    assert list(edf.read(tmp_path / "a.edf", ["MOVE"]).channels) == ["MOVE"]


def test_no_name_is_written_into_the_header(tmp_path):
    edf.write(tmp_path / "a.edf", example(np.random.default_rng(0)))
    assert (tmp_path / "a.edf").read_bytes()[8:168].decode().split() == [
        "X",
        "X",
        "X",
        "X",
        "Startdate",
        "X",
        "X",
        "X",
        "X",
    ]


def test_missing_values_and_values_outside_the_range(tmp_path):
    x = np.array([np.nan, 1e6, -1e6, 5.0], np.float32)
    edf.write(tmp_path / "a.edf", Recording({"A": Channel(x, 4, "uV", (-100.0, 100.0))}))
    assert np.allclose(edf.read(tmp_path / "a.edf").channels["A"].data, [0, 100, -100, 5], atol=0.01)


def test_units_become_microvolts(tmp_path):
    edf.write(
        tmp_path / "a.edf", Recording({"A": Channel(np.array([0.05, -0.05, 0, 0.1], np.float32), 4, "mV", (-1.0, 1.0))})
    )
    c = edf.read(tmp_path / "a.edf").channels["A"]
    assert c.unit == "uV" and np.allclose(c.data, [50, -50, 0, 100], atol=0.05) and c.limits == (-1000.0, 1000.0)


def test_a_broken_upload_is_noticed(tmp_path):
    edf.write(tmp_path / "a.edf", example(np.random.default_rng(0)))
    raw = (tmp_path / "a.edf").read_bytes()
    (tmp_path / "b.edf").write_bytes(raw[: len(raw) // 2])
    h = edf.header(tmp_path / "b.edf")
    assert h.said == 20 and 8 <= h.whole <= 10
    assert edf.read(tmp_path / "b.edf").seconds == h.whole
    (tmp_path / "c.edf").write_bytes(raw[:300])
    with pytest.raises(ValueError, match="ends inside its header"):
        edf.header(tmp_path / "c.edf")
    (tmp_path / "d.edf").write_bytes(b"PK\x03\x04 this is a zip file" * 20)
    with pytest.raises(ValueError, match="not an EDF"):
        edf.header(tmp_path / "d.edf")


def test_annotations(tmp_path):
    edf.write(
        tmp_path / "a.edf",
        Recording({"A": Channel(np.zeros(8, np.float32), 4), "EDF Annotations": Channel(np.zeros(64, np.float32), 32)}),
    )
    raw = bytearray((tmp_path / "a.edf").read_bytes())
    text = b"+0\x14\x14\x00+1.5\x1530\x14Lights off\x14\x00"
    first = 256 * 3 + 8
    raw[first : first + 64] = text.ljust(64, b"\x00")
    raw[first + 64 + 8 :] = bytes(64)
    (tmp_path / "a.edf").write_bytes(raw)
    assert edf.read(tmp_path / "a.edf").notes == [(1.5, 30.0, "Lights off")]


def test_a_rate_that_does_not_fit_is_refused(tmp_path):
    with pytest.raises(ValueError, match="whole number"):
        edf.write(tmp_path / "a.edf", Recording({"A": Channel(np.zeros(100, np.float32), 12.5)}))
