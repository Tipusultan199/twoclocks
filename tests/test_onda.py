import numpy as np
import pyarrow as pa
import pytest

from twoclocks import onda
from twoclocks.edf import Channel


@pytest.fixture
def stored(tmp_path):
    rng = np.random.default_rng(0)
    parts = {k: Channel(rng.normal(0, 40, 6400).astype(np.float32), 64) for k in ("PSG_F3", "PSG F4")}
    parts["PSG_F3"].data[100:200] = np.nan
    rows = [onda.store(tmp_path, "Night 1", "reference", "EEG", parts)]
    onda.write_tables(tmp_path, rows, [onda.note("Night 1", 0, 30, "sleep stage", "N2")])
    return tmp_path, parts


def test_round_trip(stored):
    folder, parts = stored
    back = onda.load(folder, "Night 1", "reference")
    assert list(back) == ["psg_f3", "psg_f4"]
    for a, b in zip(parts.values(), back.values(), strict=True):
        assert np.array_equal(np.isnan(a.data), np.isnan(b.data)) and np.nanmax(np.abs(a.data - b.data)) <= 0.0501


def never_missing(field):
    """Julia refuses a table if a value could be missing, also inside a list or a span."""
    inner = (
        [field.type.value_field]
        if pa.types.is_list(field.type)
        else list(field.type) if pa.types.is_struct(field.type) else []
    )
    return not field.nullable and all(map(never_missing, inner))


def test_the_tables_follow_the_onda_schemas(stored):
    for name, schema, columns in (
        (
            "signals",
            "onda.signal@2",
            {
                "recording",
                "file_path",
                "file_format",
                "span",
                "sensor_label",
                "sensor_type",
                "channels",
                "sample_unit",
                "sample_resolution_in_unit",
                "sample_offset_in_unit",
                "sample_type",
                "sample_rate",
            },
        ),
        ("annotations", "onda.annotation@1", {"recording", "id", "span"}),
    ):
        with pa.OSFile(str(stored[0] / f"onda.{name}.arrow")) as f:
            table = pa.ipc.open_file(f).read_all()
        assert table.schema.metadata[b"legolas_schema_qualified"].decode() == schema
        assert columns <= set(table.column_names)
        assert table.schema.field("span").type == onda.SPAN
        assert all(never_missing(f) for f in table.schema)


def test_names_become_simple_and_identifiers_stay_the_same():
    assert onda.snake("PSG F4-M1") == "psg_f4_m1"
    assert onda.night_id("sub-1") == onda.night_id("sub-1") != onda.night_id("sub-2")
    assert onda.stored(onda.night_id("sub-1"))[::-1] == onda.night_id("sub-1").bytes
