"""End-to-end runs of ``meds-extract-run spec=K-MIMIC``.

``test_e2e_fixture`` runs the whole pipeline (pre-stage included) on the invented workbooks from
``conftest.py`` and checks the MEDS output event by event; it needs no data access and runs in CI.

``test_e2e_real_data`` runs it on a local copy of the real release when ``KMIMIC_RAW_DIR`` points at one
(``pytest -m real_data``). Synthetic K-MIMIC is distributed under a KHDP data use agreement, so that test
asserts and reports aggregates only and never prints row-level values.
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest
from meds import (
    CodeMetadataSchema,
    DataSchema,
    DatasetMetadataSchema,
    SubjectSplitSchema,
)


def run_etl(raw_dir: Path, output_dir: Path, *extra_args: str) -> None:
    result = subprocess.run(
        [
            "meds-extract-run",
            "spec=K-MIMIC",
            f"output_dir={output_dir}",
            "do_download=false",
            f"input_dir={raw_dir}",
            *extra_args,
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"meds-extract-run failed with exit code {result.returncode}.\n"
        f"stdout:\n{result.stdout[-5000:]}\nstderr:\n{result.stderr[-5000:]}"
    )


def check_meds_layout(output_dir: Path) -> tuple[pl.DataFrame, pl.DataFrame, dict]:
    """Validate the cohort against the MEDS schemas; return (data, codes, dataset.json)."""
    shards = sorted((output_dir / "data").rglob("*.parquet"))
    assert shards, f"No MEDS data parquets under {output_dir / 'data'}"
    for fp in shards:
        DataSchema.validate(pq.read_table(fp))
    metadata = output_dir / "metadata"
    CodeMetadataSchema.validate(pq.read_table(metadata / "codes.parquet"))
    SubjectSplitSchema.validate(pq.read_table(metadata / "subject_splits.parquet"))
    dataset = json.loads((metadata / "dataset.json").read_text())
    DatasetMetadataSchema.validate(dataset)
    data = pl.read_parquet(shards)
    codes = pl.read_parquet(metadata / "codes.parquet")
    return data, codes, dataset


@pytest.fixture(scope="module")
def fixture_cohort(raw_dir, tmp_path_factory):
    output_dir = tmp_path_factory.mktemp("meds") / "MEDS_cohort"
    run_etl(raw_dir, output_dir)
    return check_meds_layout(output_dir)


def events(data: pl.DataFrame, subject_id: int) -> list[tuple]:
    return (
        data.filter(pl.col("subject_id") == subject_id)
        .sort("time", "code", nulls_last=False)
        .select("time", "code", "numeric_value", "text_value")
        .rows()
    )


def test_fixture_dataset_metadata(fixture_cohort):
    data, codes, dataset = fixture_cohort
    assert dataset["dataset_name"] == "K-MIMIC"
    assert dataset["dataset_version"].startswith("SYN-ICU:")
    assert dataset["site_id_columns"] == ["hospital_id"]
    assert sorted(data["subject_id"].unique()) == [1, 2, 3]
    # Every emitted code has a metadata row with a description.
    assert data.select("code").unique().join(codes, on="code", how="anti").is_empty()
    assert codes["description"].null_count() == 0


def test_fixture_subject_2_events(fixture_cohort):
    """Subject 2 dies in hospital: birth, sex, admission, ICU, chart, lab, output, codes, death."""
    data, _, _ = fixture_cohort
    t = datetime.fromisoformat
    assert events(data, 2) == [
        (None, "GENDER//F", None, None),
        (t("2105-01-01"), "MEDS_BIRTH", None, None),
        (t("2160-03-01 10:00"), "HOSPITAL_ADMISSION//ELECTIVE//UNK", None, None),
        (t("2160-03-01 10:00"), "INSURANCE//NHI", None, None),
        (t("2160-03-01 10:00"), "MARITAL_STATUS//SINGLE", None, None),
        (t("2160-03-01 10:00"), "NATIONALITY//KOREAN", None, None),
        (t("2160-03-01 10:00"), "TRANSFER_TO//admit//SICU", None, None),
        (t("2160-03-01 11:00"), "ICU_ADMISSION//SICU", None, None),
        (t("2160-03-01 12:00"), "ICU_CHART//CHART0000000001//bpm", 101.5, None),
        (t("2160-03-02 06:00"), "LAB//SPECIMEN_COLLECTED//LAB00002", None, None),
        (t("2160-03-02 07:15"), "LAB//RESULT//LAB00002//mmol/L", 140.0, None),
        (t("2160-03-02 08:00"), "SUBJECT_FLUID_OUTPUT//OUTPT0000000001//ml", 300.0, None),
        (t("2160-03-05 16:30"), "DIAGNOSIS//KCD7//J189", None, None),
        (t("2160-03-05 16:30"), "HOSPITAL_DISCHARGE//DIED", None, None),
        (t("2160-03-05 16:30"), "ICU_DISCHARGE//SICU", None, None),
        (t("2160-03-05 16:30"), "MEDS_DEATH", None, None),
        (t("2160-03-05 16:30"), "PROCEDURE//ICD9CM//M5850", None, None),
    ]


def test_fixture_subject_1_details(fixture_cohort):
    data, codes, _ = fixture_cohort
    s1 = data.filter(pl.col("subject_id") == 1)
    by_code = {r["code"]: r for r in s1.to_dicts()}

    assert "MEDS_DEATH" not in by_code
    assert {"ED_REGISTRATION", "ED_OUT"} <= by_code.keys()
    # Categorical chart text goes to text_value only.
    assert by_code["ICU_CHART//CHART0000000002//-"]["text_value"] == "Alert"
    assert by_code["ICU_CHART//CHART0000000002//-"]["numeric_value"] is None
    # Lab reference ranges are parsed, and the leading zero of the ICD-9 code is restored.
    assert by_code["LAB//RESULT//LAB00001//mg/dL"]["ref_range_lower"] == pytest.approx(0.5)
    assert by_code["PROCEDURE//ICD9CM//03.31"]["time"] == datetime(2150, 1, 10, 9)
    # eMAR joins its infusion rate from emar_detail.
    med = by_code["MEDICATION//Norepinephrine 4mg/4ml inj//Administered"]
    assert med["infusion_rate_hr"] == pytest.approx(5.0) and med["emar_id"] == "9001"
    assert med["icustay_id"] == 11 and med["hadm_id"] == "a" * 30
    # Infusions: amount at the end, weight at the start.
    assert by_code["INFUSION_END//INPUT0000000001"]["numeric_value"] == pytest.approx(250.0)
    assert by_code["INFUSION_END//INPUT0000000001"]["unit"] == "ml"
    assert by_code["SUBJECT_WEIGHT_AT_INFUSION//KG"]["numeric_value"] == pytest.approx(68.5)

    meta = {r["code"]: r for r in codes.to_dicts()}
    assert meta["ICU_CHART//CHART0000000001//bpm"]["description"] == "Heart Rate"
    # Extra metadata columns are lists (one entry per distinct value).
    assert meta["LAB//RESULT//LAB00001//mg/dL"]["edi_code"] == ["C0000001"]
    assert meta["MEDICATION//Norepinephrine 4mg/4ml inj//Administered"]["drug_itemid"] == [
        "1234567890123456789"
    ]
    assert meta["DIAGNOSIS//KCD7//I219"]["parent_codes"] == ["ICD10/I21"]
    assert meta["PROCEDURE//ICD9CM//03.31"]["parent_codes"] == ["ICD9Proc/03.31"]
    assert not meta["PROCEDURE//ICD9CM//M5850"]["parent_codes"]


def test_fixture_nan_strings_are_null(fixture_cohort):
    data, _, _ = fixture_cohort
    for col in ("numeric_value", "ref_range_lower", "ref_range_upper"):
        assert data[col].is_nan().sum() == 0


def test_fixture_subject_3_missing_fields(fixture_cohort):
    """No anchor_age -> no birth event; null care unit -> UNK; null insurance -> no event."""
    data, _, _ = fixture_cohort
    codes3 = set(data.filter(pl.col("subject_id") == 3)["code"])
    assert "MEDS_BIRTH" not in codes3
    assert {"ICU_ADMISSION//UNK", "ICU_DISCHARGE//UNK"} <= codes3
    assert not any(c.startswith("INSURANCE//") for c in codes3)
    assert {"PROCEDURE//START//PROC000001", "PROCEDURE//END//PROC000001"} <= codes3


REAL_DIR = os.environ.get("KMIMIC_RAW_DIR")


def test_fixture_cleanup_intermediates(raw_dir, tmp_path):
    """The cleanup override documented in the README leaves only the cohort, and a re-run is a no-op."""
    output_dir = tmp_path / "MEDS_cohort"
    cleanup = "overrides=['cleanup_intermediates=true']"
    run_etl(raw_dir, output_dir, cleanup)
    check_meds_layout(output_dir)
    visible = sorted(p.name for p in output_dir.iterdir() if not p.name.startswith("."))
    assert visible == ["data", "metadata"]

    data_mtimes = {fp: fp.stat().st_mtime_ns for fp in (output_dir / "data").rglob("*.parquet")}
    run_etl(raw_dir, output_dir, cleanup)
    assert {fp: fp.stat().st_mtime_ns for fp in (output_dir / "data").rglob("*.parquet")} == data_mtimes


@pytest.mark.real_data
@pytest.mark.skipif(not REAL_DIR, reason="set KMIMIC_RAW_DIR to a local copy of the K-MIMIC release")
def test_e2e_real_data(tmp_path):
    """Full ETL on the real release; asserts aggregate invariants only (no row-level output)."""
    raw = Path(REAL_DIR)
    output_dir = tmp_path / "MEDS_cohort"
    run_etl(raw, output_dir)
    data, codes, dataset = check_meds_layout(output_dir)

    n_patients = pl.read_excel(raw / "syn_patients.xlsx", engine="calamine", columns=["subject_id"]).height
    assert data["subject_id"].n_unique() == n_patients
    assert data.select("code").unique().join(codes, on="code", how="anti").is_empty()
    assert data.filter(pl.col("time").is_null())["code"].str.starts_with("GENDER//").all()
    for col in ("numeric_value", "ref_range_lower", "ref_range_upper"):
        assert data[col].is_nan().sum() == 0, f"NaN in {col}"

    counts = data.group_by("source_block").len().sort("source_block")
    print(
        f"\n{data.height} events, {n_patients} subjects, {codes.height} codes; {dataset['dataset_version']}"
    )
    for block, n in counts.iter_rows():
        print(f"  {block:<40} {n}")
