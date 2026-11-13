# K-MIMIC MEDS Extraction ETL

[![tests](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/tests.yaml/badge.svg)](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/tests.yaml)
[![code-quality](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/code-quality-main.yaml/badge.svg)](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/code-quality-main.yaml)
![python](https://img.shields.io/badge/-Python_3.11--3.13-blue?logo=python&logoColor=white)
[![license](https://img.shields.io/badge/License-MIT-green.svg?labelColor=gray)](https://github.com/rvandewater/K_MIMIC_MEDS#license)

An ETL that converts the **Synthetic K-MIMIC (SYN-ICU)** Korean ICU dataset, published by the
[Korea Health Data Platform (KHDP)](https://khdp.net/database/data-search-detail/SYN-ICU), into the
[MEDS](https://medical-event-data-standard.github.io/) format. It is built on
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) 0.8 and generated from the
[ETL_MEDS_Template](https://github.com/Medical-Event-Data-Standard/ETL_MEDS_Template); its code
conventions follow [MIMIC-IV-MEDS](https://github.com/Medical-Event-Data-Standard/MIMIC_IV_MEDS),
so that the two outputs share code shapes wherever the source tables agree.

## Usage

```bash
pip install git+https://github.com/rvandewater/K_MIMIC_MEDS  # or: uv sync, from a clone
meds-extract-run spec=K-MIMIC output_dir=/path/to/output \
	do_download=false input_dir=/path/to/Synthetic-K-MIMIC
```

`input_dir` is the directory holding the release's workbooks (`syn_patients.xlsx`,
`syn_admissions.xlsx`, ... — 15 files). The full release converts in about 15 seconds.

The output directory contains the MEDS cohort (`data/` and `metadata/`), with the dataset name and
version stamped in `metadata/dataset.json` (`dataset_version` is `SYN-ICU:<this package's version>`).
Run-internal artifacts land under `output_dir/.meds_extract_run/` and the per-stage directories; pass
`do_cleanup_intermediates=true` to delete those after a successful run.

### Data access

Synthetic K-MIMIC is distributed by KHDP after registration and approval; it is not included here
and has no download API, so the ETL always reads a local copy. Instead of `input_dir=`, you can set
`KMIMIC_RAW_DIR` and omit `do_download=false`: `meds-extract-download` then copies the workbooks into
the run's download directory first.

## How this package works

The ETL is one MESSY file,
[`src/K_MIMIC_MEDS/configs/event_configs.yaml`](src/K_MIMIC_MEDS/configs/event_configs.yaml),
registered with `meds-extract-run` under the name `K-MIMIC`, plus one small pre-stage:

1. **`kmimic_xlsx_to_parquet`** ([source](src/K_MIMIC_MEDS/kmimic_xlsx_to_parquet.py)). K-MIMIC ships
   one Excel workbook per table, which MEDS-Extract cannot read. This MEDS-Transforms stage, declared
   under `etl.pre_stages`, stages every workbook as `<table>.parquet`, reading **every cell as a
   string**, as a csv source would be read. MEDS-Extract then reads those files in place of the raw
   tables; the raw directory is never modified.
2. **The canonical MEDS-Extract pipeline** runs the event conversion declared in the MESSY file. All
   parsing happens there: timestamps (ISO-8601, `T` separator) are parsed strictly, so a format
   change in a future release fails loudly; numbers are cast only when they are numbers.

### Events

| Source table                     | Event code(s)                                                                                                                                                                         | Time                         | Value / extension columns                                                |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------ |
| `syn_patients`                   | `GENDER//{sex}`; `MEDS_BIRTH`; `MEDS_DEATH`                                                                                                                                           | static; year of birth; death | birth year = `anchor_year - anchor_age`; death = `deathtime`, else `dod` |
| `syn_admissions`                 | `HOSPITAL_ADMISSION//{type}//{location}`, `HOSPITAL_DISCHARGE//{location}`, `ED_REGISTRATION`, `ED_OUT`, `INSURANCE//`, `MARITAL_STATUS//`, `NATIONALITY//`, (`LANGUAGE//`, `RACE//`) | admit / discharge / ED times | `hadm_id`, `hospital_id` (site)                                          |
| `syn_transfers`                  | `TRANSFER_TO//{eventtype}//{careunit}`                                                                                                                                                | `intime`                     | `transfer_id`                                                            |
| `syn_icustays`                   | `ICU_ADMISSION//{first_careunit}`, `ICU_DISCHARGE//{last_careunit}`                                                                                                                   | `intime` / `outtime`         | `icustay_id`                                                             |
| `syn_diagnoses_icd`              | `DIAGNOSIS//{icd_version}//{icd_code}` (KCD)                                                                                                                                          | hospital discharge           | `seq_num`; parent `ICD10/<3-char category>`                              |
| `syn_procedures_icd`             | `PROCEDURE//{icd_version}//{icd_code}`                                                                                                                                                | hospital discharge           | `seq_num`; parent `ICD9Proc/<code>` for ICD-9 codes                      |
| `syn_labevents`                  | `LAB//SPECIMEN_COLLECTED//{itemid}`, `LAB//RESULT//{itemid}//{unit}`                                                                                                                  | `charttime` / `storetime`    | `numeric_value`, `ref_range_lower/upper`                                 |
| `syn_emar` (+ `syn_emar_detail`) | `MEDICATION//{medication}//{event_txt}`                                                                                                                                               | `charttime`                  | `emar_id`, `emar_seq`, `infusion_rate_hr/min`                            |
| `syn_chartevents`                | `ICU_CHART//{itemid}//{unit}`                                                                                                                                                         | `charttime`                  | `numeric_value`, or `text_value` for categorical items                   |
| `syn_procedureevents`            | `PROCEDURE//START//{itemid}`, `PROCEDURE//END//{itemid}`                                                                                                                              | start / end                  |                                                                          |
| `syn_inputevents`                | `INFUSION_START//{itemid}`, `INFUSION_END//{itemid}`, `SUBJECT_WEIGHT_AT_INFUSION//KG`                                                                                                | start / end                  | amount + `unit` at the end; weight (kg)                                  |
| `syn_outputevents`               | `SUBJECT_FLUID_OUTPUT//{itemid}//{unit}`                                                                                                                                              | `charttime`                  | `numeric_value`                                                          |

`metadata/codes.parquet` gives every code a description: item labels from `syn_d_items` (chart,
input, output and procedure events) and `syn_d_labitems` (labs, plus their Korean EDI code in an
`edi_code` column), and a generated description elsewhere. Every event also keeps `hadm_id` (a string
in this release) and, for ICU-linked tables, `icustay_id`.

### Decisions worth knowing

- **Diagnoses and ICD procedures are timed at hospital discharge**, as in MIMIC-IV-MEDS, because
  billing codes are assigned then. Diagnoses have no time of their own, and making them static would
  leak an admission's diagnoses into every earlier prediction time. Procedures carry only a date.
- **Lab results are timed at `storetime`** (when the value became available), with a separate
  `LAB//SPECIMEN_COLLECTED` event at `charttime`, as in MIMIC-IV-MEDS.
- **Chart events use `ICU_CHART//`**, not the historical `LAB//` prefix that MIMIC-IV-MEDS is
  retiring (MIMIC_IV_MEDS#64).
- **Diagnosis vocabulary.** `icd_version` names the vocabulary itself (KCD, the Korean Classification
  of Diseases), so it is the code's second segment. KCD keeps WHO ICD-10's three-character categories,
  which become the parent code (OMOP `ICD10`). Finer KCD codes add Korean extensions and are not mapped.
- **ICD-9 procedure codes.** The release labels every procedure `ICD9CM`, but only the dotted codes
  are ICD-9-CM procedure codes; they get an `ICD9Proc` parent. The workbook stores them as Excel
  numbers, which drops a leading zero (`03.31` becomes `3.31`); the ETL restores it. A lost trailing
  zero (`96.70` becomes `96.7`) cannot be told apart from a valid shorter code and is left as is.
- **`nan` strings.** The lab reference ranges use the literal string `nan` for "none". Values are cast
  to floats only when they look like numbers, so these become nulls rather than NaN.
- **Columns that are empty in this release** (`admission_location`, `language`, `ethnicity`,
  `inputevents.rate`) are still mapped, so a release that fills them works unchanged. Their events
  are simply dropped (MEDS-Extract logs `dropped N/N rows with null code`, which is expected).
- **Not extracted:** `hospital_expire_flag` and `icu_expire_flag` (derivable from the death and
  discharge events), `procedureevents.value`, `storetime` of chart, input and output events, and the
  `itemid` columns of the two ICD tables (they do not resolve in either dictionary).

### Known properties of the synthetic release

These were measured on the SYN-ICU release (aggregate counts only). The ETL reproduces the source
faithfully and does **not** filter them, so decide how to handle them when defining tasks:

- **Events outside their stay.** 15–22% of chart, input, output, procedure, lab and eMAR events fall
  after the admission's hospital discharge, and 31% of ICU events fall after the ICU stay's
  discharge. All 88 subjects who die have events after their death (about 7% of their events).
- **Mortality flags disagree with death times.** `hospital_expire_flag` is 1 for 114 admissions, but
  only 88 have a `deathtime` (and a `dod`). `MEDS_DEATH` follows the recorded times.
- **One admission and one ICU stay per subject** (1,328 subjects), and `anchor_year` equals the
  admission year, so birth years are `admission year - anchor_age`. 79 subjects have no `anchor_age`
  and therefore no `MEDS_BIRTH` event.

## Relationship to K-MIMIC-MEDS

[ji-ch01/K-MIMIC-MEDS](https://github.com/ji-ch01/K-MIMIC-MEDS) (Choi et al., SD4H @ ICML 2026) was
the first MEDS conversion of this dataset. It is a standalone pandas pipeline that also carries
validation notebooks, label extraction and benchmark experiments. This package covers only the ETL,
on the current MEDS stack. The main differences:

- It runs on MEDS-Extract 0.8 / MEDS 0.4 as a registered, config-only spec (one `meds-extract-run`
  command, provenance in `dataset.json`, MEDS schema-valid output) rather than custom conversion code.
- Diagnoses are placed at discharge instead of being static codes (which leak future information),
  and lab results at `storetime`.
- Identifiers are kept as they are (`subject_id` and `stay_id` are integers in this release), with
  no hashing.
- Codes follow current MIMIC-IV-MEDS shapes (`ICU_CHART//`, `LAB//RESULT//`, `TRANSFER_TO//`,
  `INFUSION_START/END//`, `SUBJECT_FLUID_OUTPUT//`), and `codes.parquet` carries descriptions from
  the K-MIMIC dictionaries and ontology parents where they can be derived safely.

## Development

```bash
uv sync --group dev --group tests
uv run pre-commit install
uv run pytest            # offline: config, pre-stage, and an end-to-end run on invented workbooks
KMIMIC_RAW_DIR=/path/to/Synthetic-K-MIMIC uv run pytest -m real_data -s   # full release, aggregates only
```

K-MIMIC has no open demo, so CI runs the full pipeline, pre-stage included, on a small set of invented
K-MIMIC-shaped workbooks ([`tests/conftest.py`](tests/conftest.py)) and checks the MEDS output event
by event. The `real_data` test runs the ETL on a local copy of the release and asserts aggregate
invariants only (MEDS schema validity, every subject present, every code described, no NaNs). It
never prints row-level data, in keeping with the KHDP data use terms.

This repository was generated from the
[ETL_MEDS_Template](https://github.com/Medical-Event-Data-Standard/ETL_MEDS_Template) copier
template; run `uvx copier update` (with a clean git tree) to pull in template improvements.
