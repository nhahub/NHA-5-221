import json
from pathlib import Path

from us_accidents.reporting import markdown_table, write_csv, write_json


def test_write_json_replaces_nan_with_null(tmp_path: Path):
    path = write_json(tmp_path / "out.json", {"value": float("nan"), "items": [1.5, float("inf")]})

    assert json.loads(path.read_text(encoding="utf-8")) == {"value": None, "items": [1.5, None]}


def test_write_csv_uses_field_order_and_blanks_missing(tmp_path: Path):
    path = write_csv(tmp_path / "out.csv", [{"a": 1, "b": None}], ["b", "a"])

    assert path.read_text(encoding="utf-8") == "b,a\n,1\n"


def test_markdown_table_escapes_pipes():
    table = markdown_table([{"name": "a|b"}], ["name"])

    assert "a\\|b" in table


def test_atomic_write_leaves_no_temporary_file(tmp_path: Path):
    write_json(tmp_path / "out.json", {"a": 1})

    assert [path.name for path in tmp_path.iterdir()] == ["out.json"]
