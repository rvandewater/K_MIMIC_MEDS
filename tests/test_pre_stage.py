"""Unit tests for the ``kmimic_xlsx_to_parquet`` pre-stage."""

from importlib.metadata import entry_points

import polars as pl
import pytest
from conftest import TABLES, write_workbook

from K_MIMIC_MEDS.kmimic_xlsx_to_parquet import STAGE_NAME, convert_workbook


def test_stage_is_registered():
    eps = {ep.name: ep.value for ep in entry_points(group="MEDS_transforms.stages")}
    assert eps.get(STAGE_NAME) == "K_MIMIC_MEDS.kmimic_xlsx_to_parquet:main"


def test_convert_workbook_is_all_string_and_lossless(raw_dir, tmp_path):
    out = tmp_path / "syn_labevents.parquet"
    n = convert_workbook(raw_dir / "syn_labevents.xlsx", out)
    df = pl.read_parquet(out)

    assert n == df.height == len(TABLES["syn_labevents"]["subject_id"])
    assert df.columns == list(TABLES["syn_labevents"])
    assert all(dtype == pl.String for dtype in df.schema.values())
    # Text cells survive verbatim, number cells render as their value, empty cells become null.
    assert df["charttime"].to_list() == TABLES["syn_labevents"]["charttime"]
    assert df["valuenum"].cast(pl.Float64).to_list() == TABLES["syn_labevents"]["valuenum"]
    assert df["flag"].null_count() == df.height
    assert not list(tmp_path.glob(".*.tmp")), "temporary file left behind"


def test_number_cells_render_without_float_noise(raw_dir, tmp_path):
    out = tmp_path / "syn_procedures_icd.parquet"
    convert_workbook(raw_dir / "syn_procedures_icd.xlsx", out)
    df = pl.read_parquet(out)
    assert df["icd_code"].to_list() == ["3.31", "M5850"]
    assert df["seq_num"].to_list() == ["1", "1"]


def test_multi_sheet_workbook_is_rejected(tmp_path):
    import xlsxwriter

    fp = tmp_path / "two.xlsx"
    with xlsxwriter.Workbook(fp) as wb:
        wb.add_worksheet("a").write_string(0, 0, "x")
        wb.add_worksheet("b").write_string(0, 0, "y")
    with pytest.raises(ValueError, match="2 worksheets"):
        convert_workbook(fp, tmp_path / "two.parquet")


def test_all_empty_column_stays_string(tmp_path):
    fp = tmp_path / "t.xlsx"
    write_workbook(fp, {"a": ["1", "2"], "b": [None, None]})
    convert_workbook(fp, tmp_path / "t.parquet")
    assert pl.read_parquet(tmp_path / "t.parquet").schema == {"a": pl.String, "b": pl.String}
