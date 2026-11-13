"""Shared fixtures: a tiny, entirely invented K-MIMIC-shaped release written as .xlsx workbooks.

K-MIMIC has no open demo, so CI runs the full ETL against this fixture instead. Every value below is
made up for the test; only the table and column names follow the Synthetic K-MIMIC (SYN-ICU) release.
Cells are written with their Python types (str -> text cell, int/float -> number cell, None -> empty),
which exercises the same mix the real workbooks contain (timestamps stored as text, codes stored as
numbers, and so on).
"""

from __future__ import annotations

from pathlib import Path

import pytest

HADM = {1: "a" * 30, 2: "b" * 30, 3: "c" * 30}

TABLES: dict[str, dict[str, list]] = {
    "syn_patients": {
        "subject_id": ["1", "2", "3"],
        "sex": ["M", "F", "F"],
        "anchor_age": [70, 55, None],
        "anchor_year": [2150, 2160, 2170],
        "anchor_year_group": ["2017 - 2019", "2017 - 2019", "2020 - 2022"],
        "dod": [None, "2160-03-05T00:00:00", None],
    },
    "syn_admissions": {
        "subject_id": ["1", "2", "3"],
        "hadm_id": [HADM[1], HADM[2], HADM[3]],
        "admittime": ["2150-01-01T08:00:00", "2160-03-01T10:00:00", "2170-06-01T12:00:00"],
        "dischtime": ["2150-01-10T09:00:00", "2160-03-05T16:30:00", "2170-06-03T11:00:00"],
        "deathtime": [None, "2160-03-05T16:30:00", None],
        "admission_type": ["EMERGENCY", "ELECTIVE", "EMERGENCY"],
        "admission_location": [None, None, None],
        "discharge_location": ["HOME", "DIED", "TRANSFER"],
        "insurance": ["NHI", "NHI", None],
        "language": [None, None, None],
        "marital_status": ["MARRIED", "SINGLE", "MARRIED"],
        "ethnicity": [None, None, None],
        "edregtime": ["2150-01-01T06:00:00", None, None],
        "edouttime": ["2150-01-01T07:45:00", None, None],
        "hospital_expire_flag": [0, 1, 0],
        "icu_expire_flag": [0, 1, 0],
        "nationality": ["KOREAN", "KOREAN", "FOREIGN"],
        "hospital_id": [1, 1, 1],
    },
    "syn_transfers": {
        "subject_id": ["1", "1", "2", "3"],
        "hadm_id": [HADM[1], HADM[1], HADM[2], HADM[3]],
        "transfer_id": ["t" * 32, "u" * 32, "v" * 32, "w" * 32],
        "eventtype": ["ED", "admit", "admit", "admit"],
        "careunit": ["ER", "MICU", "SICU", "CCU"],
        "intime": [
            "2150-01-01T06:00:00",
            "2150-01-01T08:00:00",
            "2160-03-01T10:00:00",
            "2170-06-01T12:00:00",
        ],
        "outtime": [
            "2150-01-01T08:00:00",
            "2150-01-10T09:00:00",
            "2160-03-05T16:30:00",
            "2170-06-03T11:00:00",
        ],
    },
    "syn_icustays": {
        "subject_id": ["1", "2", "3"],
        "hadm_id": [HADM[1], HADM[2], HADM[3]],
        "stay_id": ["11", "22", "33"],
        "first_careunit": ["MICU", "SICU", None],
        "last_careunit": ["MICU", "SICU", None],
        "intime": ["2150-01-01T09:00:00", "2160-03-01T11:00:00", "2170-06-01T13:00:00"],
        "outtime": ["2150-01-05T09:00:00", "2160-03-05T16:30:00", "2170-06-02T13:00:00"],
        "los": [4.0, 4.2, 1.0],
        "op_flag": [0, 1, 0],
    },
    "syn_chartevents": {
        "chartevent_id": ["1", "2", "3", "4"],
        "subject_id": ["1", "1", "2", "3"],
        "hadm_id": [HADM[1], HADM[1], HADM[2], HADM[3]],
        "stay_id": ["11", "11", "22", "33"],
        "charttime": [
            "2150-01-01T10:00:00",
            "2150-01-01T11:00:00",
            "2160-03-01T12:00:00",
            "2170-06-01T14:00:00",
        ],
        "storetime": [
            "2150-01-01T10:05:00",
            "2150-01-01T11:05:00",
            "2160-03-01T12:05:00",
            "2170-06-01T14:05:00",
        ],
        "itemid": ["CHART0000000001", "CHART0000000002", "CHART0000000001", "CHART0000000001"],
        "value": ["88", "Alert", "101.5", "72"],
        "valuenum": ["88", "Alert", "101.5", "72"],
        "valueuom": ["bpm", "-", "bpm", None],
        "warning": [0, 0, 0, 0],
    },
    "syn_labevents": {
        "labevent_id": ["1", "2"],
        "subject_id": ["1", "2"],
        "hadm_id": [HADM[1], HADM[2]],
        "specimen_id": ["100", "200"],
        "itemid": ["LAB00001", "LAB00002"],
        "charttime": ["2150-01-01T09:30:00", "2160-03-02T06:00:00"],
        "storetime": ["2150-01-01T10:30:00", "2160-03-02T07:15:00"],
        "value": [1.2, 140.0],
        "valuenum": [1.2, 140.0],
        "valueuom": ["mg/dL", "mmol/L"],
        "ref_range_lower": [0.5, "nan"],
        "ref_range_upper": [1.3, "nan"],
        "flag": [None, None],
        "comments": [None, None],
        "stay_id": ["11", "22"],
    },
    "syn_inputevents": {
        "inputevent_id": ["1"],
        "subject_id": ["1"],
        "hadm_id": [HADM[1]],
        "icustay_id": ["11"],
        "starttime": ["2150-01-02T08:00:00"],
        "endtime": ["2150-01-02T09:00:00"],
        "itemid": ["INPUT0000000001"],
        "amount": [250.0],
        "amountuom": ["ml"],
        "rate": [None],
        "rateuom": [None],
        "patientweight": [68.5],
        "storetime": ["2150-01-02T09:05:00"],
        "cgid": [None],
        "orderid": [None],
        "linkorderid": [None],
    },
    "syn_outputevents": {
        "outputevent_id": ["1"],
        "subject_id": ["2"],
        "hadm_id": [HADM[2]],
        "icustay_id": ["22"],
        "charttime": ["2160-03-02T08:00:00"],
        "storetime": ["2160-03-02T08:10:00"],
        "itemid": ["OUTPT0000000001"],
        "value": [300.0],
        "valueuom": ["ml"],
        "warning": [0],
    },
    "syn_procedureevents": {
        "procedureevent_id": ["1"],
        "subject_id": ["3"],
        "hadm_id": [HADM[3]],
        "stay_id": ["33"],
        "starttime": ["2170-06-01T15:00:00"],
        "endtime": ["2170-06-02T10:00:00"],
        "storetime": ["2170-06-02T10:05:00"],
        "itemid": ["PROC000001"],
        "value": [1],
        "valueuom": [None],
        "location": [None],
        "locationcategory": [None],
        "ordercategoryname": [None],
        "secondaryordercategoryname": [None],
        "ordercategorydescription": [None],
        "patientweight": [55.0],
    },
    "syn_emar": {
        "subject_id": ["1"],
        "hadm_id": [HADM[1]],
        "emar_id": ["9001"],
        "emar_seq": [1],
        "poe_id": [None],
        "pharmacy_id": ["7001"],
        "charttime": ["2150-01-02T12:00:00"],
        "medication": ["Norepinephrine 4mg/4ml inj"],
        "event_txt": ["Administered"],
        "storetime": ["2150-01-02T12:01:00"],
        "emar_type": ["IV"],
        "itemid": ["1234567890123456789"],
        "stay_id": ["11"],
    },
    "syn_emar_detail": {
        "subject_id": ["1"],
        "hadm_id": [HADM[1]],
        "emar_id": ["9001"],
        "emar_seq": [1],
        "parent_field_ordinal": [None],
        "pharmacy_id": ["7001"],
        "note_txt": [None],
        "on_off": [None],
        "infusion_rate_day": [None],
        "infusion_rate_hr": [5.0],
        "infusion_rate_min": [None],
        "itemid": ["1234567890123456789"],
        "stay_id": ["11"],
    },
    "syn_diagnoses_icd": {
        "subject_id": ["1", "2"],
        "hadm_id": [HADM[1], HADM[2]],
        "seq_num": [1, 1],
        "icd_code": ["I219", "J189"],
        "icd_version": ["KCD7", "KCD7"],
        "itemid": [None, None],
        "is_icu": [None, None],
    },
    "syn_procedures_icd": {
        "subject_id": ["1", "2"],
        "hadm_id": [HADM[1], HADM[2]],
        "seq_num": [1, 1],
        "chartdate": ["2150-01-03T00:00:00", "2160-03-02T00:00:00"],
        # A dotted ICD-9 code stored as an Excel number with its leading zero lost (03.31), and a
        # letter-first code stored as text.
        "icd_code": [3.31, "M5850"],
        "icd_version": ["ICD9CM", "ICD9CM"],
        "itemid": ["PXITEM000001", None],
        "stay_id": ["11", "22"],
    },
    "syn_d_items": {
        "itemid": ["CHART0000000001", "CHART0000000002", "INPUT0000000001", "OUTPT0000000001", "PROC000001"],
        "label": ["Heart Rate", "Mental status", "Normal saline", "Urine", "Arterial line"],
        "abbreviation": ["HR", "MS", "NS", "UO", "AL"],
        "linksto": ["chartevents", "chartevents", "inputevents", "outputevents", "procedureevents"],
        "category": ["Vitals", "Neuro", "Fluids", "Output", "Lines"],
        "unitname": ["bpm", "-", "ml", "ml", "-"],
        "param_type": ["Numeric", "Text", "Solution", "Numeric", "Process"],
        "lownormalvalue": [60, None, None, None, None],
        "highnormalvalue": [100, None, None, None, None],
    },
    "syn_d_labitems": {
        "itemid": ["LAB00001", "LAB00002"],
        "label": ["Creatinine", "Sodium"],
        "fluid": ["Blood", "Blood"],
        "category": ["Chemistry", "Chemistry"],
        "edi_code": ["C0000001", "C0000002"],
    },
}


def write_workbook(fp: Path, table: dict[str, list]) -> None:
    """Write ``table`` (column -> values) to a single-sheet workbook, typing each cell by its value."""
    import xlsxwriter

    with xlsxwriter.Workbook(fp) as wb:
        ws = wb.add_worksheet("Sheet1")
        for j, col in enumerate(table):
            ws.write_string(0, j, col)
            for i, v in enumerate(table[col], start=1):
                if v is None:
                    continue
                if isinstance(v, str):
                    ws.write_string(i, j, v)
                else:
                    ws.write_number(i, j, v)


@pytest.fixture(scope="session")
def raw_dir(tmp_path_factory) -> Path:
    """A directory of invented K-MIMIC-shaped .xlsx workbooks, one per table."""
    d = tmp_path_factory.mktemp("kmimic_raw")
    for name, table in TABLES.items():
        write_workbook(d / f"{name}.xlsx", table)
    return d
