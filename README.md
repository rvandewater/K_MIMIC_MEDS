# K-MIMIC MEDS Extraction ETL

[![tests](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/tests.yaml/badge.svg)](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/tests.yaml)
[![code-quality](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/code-quality-main.yaml/badge.svg)](https://github.com/rvandewater/K_MIMIC_MEDS/actions/workflows/code-quality-main.yaml)
![python](https://img.shields.io/badge/-Python_3.11--3.13-blue?logo=python&logoColor=white)
[![license](https://img.shields.io/badge/License-MIT-green.svg?labelColor=gray)](https://github.com/rvandewater/K_MIMIC_MEDS#license)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25602523.svg)](https://doi.org/10.5281/zenodo.25602523)

An ETL that converts the **Synthetic K-MIMIC (SYN-ICU)** Korean ICU dataset, published by the
[Korea Health Data Platform (KHDP)](https://khdp.net/database/data-search-detail/SYN-ICU), into the
[MEDS](https://medical-event-data-standard.github.io/) format. It is built on
[MEDS-Extract](https://github.com/mmcdermott/MEDS_extract) 0.9 and generated from the
[ETL_MEDS_Template](https://github.com/Medical-Event-Data-Standard/ETL_MEDS_Template); its code
conventions follow [MIMIC-IV-MEDS](https://github.com/Medical-Event-Data-Standard/MIMIC_IV_MEDS),
so that the two outputs share code shapes wherever the source tables agree.

> [!WARNING]
> The synthetic release has timing inconsistencies that this ETL keeps as recorded:
>
> - 11–19% of chart, lab, medication, fluid and procedure events fall after hospital discharge.
> - Every deceased subject has events after death.
> - 26 admissions are flagged as in-hospital deaths but have no death time.
>
> Read [Data quality of the synthetic release](#data-quality-of-the-synthetic-release) before
> building tasks on the output.

## Usage

```bash
pip install K-MIMIC-MEDS
# or the development version: pip install git+https://github.com/rvandewater/K_MIMIC_MEDS
meds-extract-run spec=K-MIMIC output_dir=/path/to/output \
	do_download=false input_dir=/path/to/Synthetic-K-MIMIC
```

`input_dir` is the directory holding the release's workbooks (`syn_patients.xlsx`,
`syn_admissions.xlsx`, ... — 15 files). The full release converts in about 15 seconds.

The output directory contains the MEDS cohort (`data/` and `metadata/`), with the dataset name and
version stamped in `metadata/dataset.json` (`dataset_version` is `SYN-ICU:<this package's version>`).
Run-internal artifacts land under `output_dir/.meds_extract_run/` and the per-stage directories; pass
`"overrides=['cleanup_intermediates=true']"` to delete the per-stage directories after a successful
run (re-running the same command afterwards still exits immediately).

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

## Data quality of the synthetic release

The ETL reproduces the SYN-ICU release **as recorded and does not drop any event**. The release has
timing inconsistencies that matter for any task built on it. Decide how to handle them before
defining tasks, and record that choice with your results. The figures below were measured on the
SYN-ICU release with aggregate-only scripts.

### 1. Many events fall after hospital discharge

Every subject has exactly one admission. A large share of bedside and laboratory events are
timestamped after that admission's `dischtime`. For the late events, the median delay is about
6 hours and the maximum about 26 hours.

| Source table (time column)          | Events after hospital discharge |
| ----------------------------------- | ------------------------------- |
| `syn_chartevents` (`charttime`)     | 15.5%                           |
| `syn_labevents` (`charttime`)       | 10.7%                           |
| `syn_emar` (`charttime`)            | 14.7%                           |
| `syn_outputevents` (`charttime`)    | 16.1%                           |
| `syn_inputevents` (`starttime`)     | 19.1%                           |
| `syn_procedureevents` (`starttime`) | 18.6%                           |

- **ICU stays:** 31% of ICU events (chart, input, output, procedure) fall after the ICU stay's
  `outtime`.
- **Not affected:** admissions, ICU stays, transfers, diagnoses and ICD procedures all lie within the
  admission. No event falls before the admission.

### 2. Events after death

All 88 subjects who die have events after their `MEDS_DEATH`: 8,842 of their 123,676 timed events
(7.1%). Death itself always falls before the hospital discharge time.

### 3. Mortality flags disagree with death times

- **The flags:** `hospital_expire_flag` is 1 for 114 admissions, but only 88 of them have a
  `deathtime` (and `dod`). `icu_expire_flag` is 1 for exactly those 88.
- **Unrecorded deaths:** the other 26 flagged admissions have no recorded death time. The ETL emits
  `MEDS_DEATH` only from recorded times and does not extract the flags, so these 26 subjects look
  alive in the MEDS output (they end with `HOSPITAL_DISCHARGE//<location>`). No admission has a
  death time without the flag.

### What this means for tasks

- **Leakage and label noise:**

  - Windows anchored on discharge or death, such as "discharge or death in the gap window", can see
    events after the boundary.
  - Features computed over the whole stay include post-discharge measurements.
  - Mortality labels miss the 26 flagged deaths that have no time.

- **Our choice:** this package keeps the source as is, so that you can decide and so that the output
  matches the release. To drop out-of-admission events after the ETL, keep each subject's events up
  to their hospital discharge (static events have no time and are kept):

  ```python
  import polars as pl

  data = pl.read_parquet("MEDS_cohort/data/**/*.parquet")
  discharge = (
      data.filter(pl.col("code").str.starts_with("HOSPITAL_DISCHARGE//"))
      .group_by("subject_id")
      .agg(pl.col("time").max().alias("discharge_time"))
  )
  filtered = (
      data.join(discharge, on="subject_id", how="left")
      .filter(
          pl.col("time").is_null()  # static events
          | pl.col("discharge_time").is_null()  # subjects without a discharge event
          | (pl.col("time") <= pl.col("discharge_time"))
      )
      .drop("discharge_time")
  )
  ```

  Truncating at `MEDS_DEATH` (or ICU `outtime` for ICU-scoped tasks) works the same way. Write the
  result back sorted by `subject_id` and `time`, one file per original shard.

### Other properties (not errors)

- **Transfers before admission:** 562 transfers (28%) start before the hospital admission. All of
  them are ED transfers starting exactly at the admission's `edregtime`, so they are the emergency
  department stay preceding admission, as in MIMIC-IV.
- **One admission and one ICU stay per subject** (1,328 subjects).
- **Birth year:** `anchor_year` equals the admission year, so birth years are
  `admission year - anchor_age`. The 79 subjects without an `anchor_age` have no `MEDS_BIRTH` event.

## Relationship to K-MIMIC-MEDS

[ji-ch01/K-MIMIC-MEDS](https://github.com/ji-ch01/K-MIMIC-MEDS) (Choi et al., SD4H @ ICML 2026) was
the first MEDS conversion of this dataset. It is a standalone pandas pipeline that also carries
validation notebooks, label extraction and benchmark experiments. This package covers only the ETL,
on the current MEDS stack. The main differences:

- It runs on MEDS-Extract 0.9 / MEDS 0.4 as a registered, config-only spec (one `meds-extract-run`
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
# Offline: config, pre-stage, and an end-to-end run on invented workbooks
uv run pytest
# The full release, aggregate output only
KMIMIC_RAW_DIR=/path/to/Synthetic-K-MIMIC uv run pytest -m real_data -s
```

K-MIMIC has no open demo, so CI runs the full pipeline, pre-stage included, on a small set of invented
K-MIMIC-shaped workbooks ([`tests/conftest.py`](tests/conftest.py)) and checks the MEDS output event
by event. The `real_data` test runs the ETL on a local copy of the release and asserts aggregate
invariants only (MEDS schema validity, every subject present, every code described, no NaNs). It
never prints row-level data, in keeping with the KHDP data use terms.

[`tests/regression/full_summary_stats.json`](tests/regression/full_summary_stats.json) is the
[meds_summary_stats](https://github.com/Medical-Event-Data-Standard/meds_summary_stats) 0.0.4 fingerprint
of a full-release build, with default settings (cells under 20 subjects suppressed, moments only). It
holds no code strings or row-level values. The
[MEDS website](https://medical-event-data-standard.github.io/datasets)'s Dataset statistics page reads
it. To regenerate it after an ETL change:

```bash
meds-extract-run spec=K-MIMIC output_dir=$OUT do_download=false input_dir=$KMIMIC_RAW_DIR
uvx --python 3.12 --from meds-summary-stats==0.0.4 \
	extract_MEDS_summary_stats $OUT -o tests/regression/full_summary_stats.json
```

This repository was generated from the
[ETL_MEDS_Template](https://github.com/Medical-Event-Data-Standard/ETL_MEDS_Template) copier
template; run `uvx copier update` (with a clean git tree) to pull in template improvements.

## Releasing to PyPI

Releases are published by [`python-build.yaml`](.github/workflows/python-build.yaml) with PyPI
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API token is stored anywhere.
The version comes from the git tag (setuptools-scm).

One-time setup:

1. On PyPI, open [Publishing](https://pypi.org/manage/account/publishing/), add a pending GitHub
   publisher, and enter project name `K-MIMIC-MEDS`, owner `rvandewater`, repository
   `K_MIMIC_MEDS`, workflow `python-build.yaml` and environment `pypi`. The first publish then
   creates the project.
2. On GitHub, create the `pypi` environment under *Settings → Environments* (optionally with yourself
   as required reviewer, so every release waits for a click).

Each release:

```bash
# Check the build locally first
uv build && uvx twine check --strict dist/*
git tag -a 0.1.0 -m "K-MIMIC-MEDS 0.1.0"
git push origin 0.1.0
```

The tag push builds the sdist and wheel, uploads them to PyPI, and creates a GitHub release with
Sigstore signatures. Pushes without a tag only build. Zenodo archives each GitHub release, with the metadata in
[`.zenodo.json`](.zenodo.json); see [Citation](#citation).

## Citation

If you use this ETL, cite this software and the dataset you built with it.

**This ETL.** Every GitHub release of this repository is archived on [Zenodo](https://zenodo.org/); the DOI
[10.5281/zenodo.25602523](https://doi.org/10.5281/zenodo.25602523) covers all versions and always resolves to the
latest one. GitHub's *Cite this repository* button reads [`CITATION.cff`](CITATION.cff).

```bibtex
@software{vandewater2026kmimicmeds,
  author = {van de Water, Robin},
  title = {{K-MIMIC-MEDS}: a {MEDS-Extract} {ETL} for {Synthetic} {K-MIMIC} ({SYN-ICU})},
  year = {2026},
  publisher = {Zenodo},
  doi = {10.5281/zenodo.25602523},
  url = {https://doi.org/10.5281/zenodo.25602523}
}
```

**Synthetic K-MIMIC (SYN-ICU).** The [KHDP page](https://khdp.net/database/data-search-detail/SYN-ICU) gives a DOI
but no citation text and no paper, so this citation is built from its metadata. Cite the version you built from.

- Seoul National University Hospital. (2025). Synthetic K-MIMIC Dataset (SYN-ICU) (version 2.0.0) [Data set]. Korea Health Data Platform (KHDP). <https://doi.org/10.23421/2025.0723>

```bibtex
@misc{snuh2025synicu,
  author = {{Seoul National University Hospital}},
  title = {Synthetic {K-MIMIC} Dataset ({SYN-ICU})},
  howpublished = {Korea Health Data Platform (KHDP)},
  note = {Version 2.0.0},
  year = {2025},
  doi = {10.23421/2025.0723},
  url = {https://doi.org/10.23421/2025.0723}
}
```
