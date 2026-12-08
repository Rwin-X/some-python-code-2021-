import pytest

from core.formats import FORMATS, export_records, format_for_path, import_records
from core.models import Record, Store, category_counts

SAMPLE = [
    Record("Plain", "Work", "hello", "2026-01-01T10:00:00"),
    Record("Multi\nline | pipe", "work", "line1\nline2, \"quoted\"", "2026-01-02T10:00:00"),
    Record("Persian", "Notes", "\u0633\u0644\u0627\u0645 \u062f\u0646\u06cc\u0627", "2026-01-03T10:00:00"),
    Record("Formula", "Notes", "=1+1", "2026-01-04T10:00:00"),
]


@pytest.mark.parametrize("fmt", [f for f in FORMATS if f.reader], ids=lambda f: f.key)
def test_round_trip(fmt, tmp_path):
    path = tmp_path / ("data" + fmt.primary)
    export_records(path, SAMPLE, fmt)
    loaded = import_records(path)
    assert [r.to_dict() for r in loaded] == [r.to_dict() for r in SAMPLE]


@pytest.mark.parametrize("fmt", [f for f in FORMATS if not f.reader], ids=lambda f: f.key)
def test_write_only_formats(fmt, tmp_path):
    path = tmp_path / ("data" + fmt.primary)
    export_records(path, SAMPLE, fmt)
    assert "Persian" in path.read_text(encoding="utf-8")


def test_unknown_extension_rejected(tmp_path):
    path = tmp_path / "x.unknown"
    path.write_text("x")
    with pytest.raises(ValueError):
        import_records(path)
    assert format_for_path("a.JSON").key == "json"


def test_csv_without_expected_columns_gives_no_records(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    assert import_records(path) == []


def test_category_counts_case_insensitive():
    assert category_counts(SAMPLE) == [("Notes", 2), ("Work", 2)]


def test_store_save_load_and_corrupt(tmp_path):
    path = tmp_path / "s" / "store.json"
    store = Store(path)
    store.records.extend(SAMPLE)
    store.save()
    again = Store(path)
    again.load()
    assert [r.to_dict() for r in again.records] == [r.to_dict() for r in SAMPLE]

    path.write_text("{not json", encoding="utf-8")
    broken = Store(path)
    broken.load()
    assert broken.records == []
    assert path.with_suffix(".corrupt").exists()
