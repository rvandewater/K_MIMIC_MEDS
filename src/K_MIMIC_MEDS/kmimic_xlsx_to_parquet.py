"""The ``kmimic_xlsx_to_parquet`` pre-stage: stage K-MIMIC's ``.xlsx`` tables as parquet.

K-MIMIC is distributed as one Excel workbook per table (``syn_patients.xlsx``, ...). MEDS-Extract reads csv
and parquet sources only, so this MEDS-Transforms stage, declared under ``etl.pre_stages`` in the MESSY file,
converts every workbook in the raw input directory into ``<prefix>.parquet`` in its own output directory.
``convert_to_parquet`` and ``extract_code_metadata`` look there first for each source prefix (MEDS-Extract's
``input_overlay_dirs``), so the event-conversion config reads the workbooks under their own names. The raw
tree is never modified.

The conversion is deliberately lossless and type-free: every cell is read as a string, exactly as a csv source
would be, and all parsing (timestamps, numbers, ids) happens in the MESSY file, where it is visible and
versioned with the rest of the ETL. Empty cells become nulls.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

STAGE_NAME = "kmimic_xlsx_to_parquet"
DEFAULT_CONFIG: dict[str, Any] = {
    # Workbooks to convert, relative to the raw input directory.
    "glob": "*.xlsx",
}


def convert_workbook(src: Path, dest: Path) -> int:
    """Convert the single worksheet of ``src`` into an all-string parquet file at ``dest``.

    Returns the number of rows written. The write is atomic (temporary file, then rename), so an interrupted
    run never leaves a truncated table behind for the next stage.
    """
    import fastexcel
    import polars as pl

    reader = fastexcel.read_excel(src)
    if len(reader.sheet_names) != 1:
        raise ValueError(
            f"{src.name} has {len(reader.sheet_names)} worksheets ({reader.sheet_names}); "
            "K-MIMIC workbooks are expected to hold exactly one table each."
        )
    df = reader.load_sheet(0, dtypes="string").to_polars()
    # A column with no non-empty cell comes back as Null-typed; keep the declared all-string schema.
    df = df.with_columns(pl.all().cast(pl.String))

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp")
    df.write_parquet(tmp)
    tmp.replace(dest)
    return df.height


def _main(cfg: Any) -> None:
    """Convert every workbook matching ``stage_cfg.glob`` in ``cfg.input_dir`` to parquet."""
    if cfg.worker != 0:
        return

    input_dir = Path(cfg.input_dir)
    output_dir = Path(cfg.stage_cfg.output_dir)
    workbooks = sorted(input_dir.glob(cfg.stage_cfg.glob))
    if not workbooks:
        raise FileNotFoundError(
            f"No workbooks matching {cfg.stage_cfg.glob!r} in {input_dir}. Point input_dir= at the "
            "directory holding the K-MIMIC .xlsx files (e.g. syn_patients.xlsx)."
        )

    for src in workbooks:
        dest = output_dir / src.relative_to(input_dir).with_suffix(".parquet")
        n_rows = convert_workbook(src, dest)
        logger.info(f"Staged {src.name} -> {dest.relative_to(output_dir)} ({n_rows} rows)")


try:
    from MEDS_transforms.stages import Stage
except ModuleNotFoundError as error:  # pragma: no cover - depends on the environment
    if error.name != "MEDS_transforms":
        raise
    main = _main
else:
    main = Stage.register(
        main_fn=_main,
        stage_name=STAGE_NAME,
        is_metadata=False,
        default_config=DEFAULT_CONFIG,
    )
