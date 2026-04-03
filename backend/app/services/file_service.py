"""File upload, validation, and management service."""

import uuid
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.uploaded_file import UploadedFile

# Column requirements per analysis type (lowercase column names)
REQUIRED_COLUMNS: dict[str, list[str]] = {
    "classical": ["genotype", "trait", "value"],
    "field_trial": ["genotype", "rep", "block", "trait", "value"],
    "gxe": ["genotype", "environment", "rep", "trait", "value"],
    "mating_designs": ["female", "male", "trait", "value"],
    "pedigree": ["individual", "sire", "dam"],
    "genomic": ["genotype", "marker", "allele"],
}

# Mapping from detected column sets to analysis type
_TYPE_SIGNATURES: list[tuple[set[str], str]] = [
    ({"female", "male", "trait", "value"}, "mating_designs"),
    ({"individual", "sire", "dam"}, "pedigree"),
    ({"genotype", "marker", "allele"}, "genomic"),
    ({"genotype", "environment", "rep", "trait", "value"}, "gxe"),
    ({"genotype", "rep", "block", "trait", "value"}, "field_trial"),
    ({"genotype", "trait", "value"}, "classical"),
]


def _detect_type(columns: list[str]) -> str | None:
    """Try to auto-detect the analysis type from column names."""
    col_set = {c.lower().strip() for c in columns}
    for required, atype in _TYPE_SIGNATURES:
        if required.issubset(col_set):
            return atype
    return None


# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------

async def save_uploaded_file(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    original_name: str,
    content: bytes,
    mime_type: str,
) -> UploadedFile:
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(original_name).suffix or ".bin"
    stored_name = f"{uuid.uuid4().hex}{ext}"
    storage_path = upload_dir / stored_name
    storage_path.write_bytes(content)

    record = UploadedFile(
        user_id=user_id,
        original_name=original_name,
        stored_name=stored_name,
        storage_path=str(storage_path.resolve()),
        file_size_bytes=len(content),
        mime_type=mime_type,
        validation_status="pending",
    )
    db.add(record)
    await db.flush()
    await db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# Validate
# ---------------------------------------------------------------------------

async def validate_file(db: AsyncSession, record: UploadedFile) -> dict[str, Any]:
    """Parse and validate an uploaded file.  Updates the record in-place."""
    errors: list[str] = []
    warnings: list[str] = []
    detected_type: str | None = None
    suggested_template: str | None = None

    path = Path(record.storage_path)

    # ---- Parse ----
    try:
        if record.mime_type == "text/csv" or path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
        else:
            df = pd.read_excel(path)
    except Exception as exc:
        errors.append(f"Failed to parse file: {exc}")
        record.validation_status = "invalid"
        record.validation_errors = {"errors": errors, "warnings": warnings}
        db.add(record)
        await db.flush()
        return {"detected_type": None, "errors": errors, "warnings": warnings, "suggested_template": None}

    # ---- Basic shape checks ----
    if df.empty:
        errors.append("File contains no data rows")
    if df.shape[1] < 2:
        errors.append("File must contain at least 2 columns")

    # ---- Column matching ----
    columns = list(df.columns)
    detected_type = _detect_type(columns)

    if detected_type:
        required = REQUIRED_COLUMNS[detected_type]
        col_lower = {c.lower().strip() for c in columns}
        missing = [r for r in required if r not in col_lower]
        if missing:
            warnings.append(f"Detected type '{detected_type}' but missing columns: {missing}")
    else:
        warnings.append(
            "Could not auto-detect analysis type from columns. "
            "Please download a template to see required column names."
        )
        # Suggest the most likely template
        suggested_template = "classical"

    # ---- Null checks ----
    null_pct = df.isnull().mean()
    high_null_cols = null_pct[null_pct > 0.5].index.tolist()
    if high_null_cols:
        warnings.append(f"Columns with >50% missing values: {high_null_cols}")

    # ---- Finalise ----
    record.detected_type = detected_type
    if errors:
        record.validation_status = "invalid"
    elif warnings:
        record.validation_status = "valid"  # warnings are non-blocking
    else:
        record.validation_status = "valid"

    record.validation_errors = {
        "errors": errors,
        "warnings": warnings,
        "detected_type": detected_type,
        "suggested_template": suggested_template,
        "shape": {"rows": df.shape[0], "columns": df.shape[1]},
    }
    db.add(record)
    await db.flush()
    await db.refresh(record)

    return {
        "detected_type": detected_type,
        "errors": errors,
        "warnings": warnings,
        "suggested_template": suggested_template,
    }


# ---------------------------------------------------------------------------
# Query helpers
# ---------------------------------------------------------------------------

async def get_user_files(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[UploadedFile], int]:
    count_stmt = (
        select(func.count())
        .select_from(UploadedFile)
        .where(UploadedFile.user_id == user_id)
    )
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = (
        select(UploadedFile)
        .where(UploadedFile.user_id == user_id)
        .order_by(UploadedFile.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    rows = await db.execute(stmt)
    return list(rows.scalars().all()), total


async def get_file(
    db: AsyncSession, file_id: uuid.UUID, user_id: uuid.UUID
) -> UploadedFile | None:
    stmt = select(UploadedFile).where(
        UploadedFile.id == file_id, UploadedFile.user_id == user_id
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def delete_file(db: AsyncSession, record: UploadedFile) -> None:
    # Remove from disk
    path = Path(record.storage_path)
    if path.is_file():
        path.unlink()
    await db.delete(record)
    await db.flush()
