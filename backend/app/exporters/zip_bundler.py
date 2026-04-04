"""Bundle Word, PDF, and Excel into a single ZIP archive."""
import io
import zipfile


def generate_zip(word_bytes: bytes, pdf_bytes: bytes, excel_bytes: bytes, job_id: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"PHENOVISTA_{job_id}_report.docx", word_bytes)
        zf.writestr(f"PHENOVISTA_{job_id}_report.pdf", pdf_bytes)
        zf.writestr(f"PHENOVISTA_{job_id}_report.xlsx", excel_bytes)
    buf.seek(0)
    return buf.read()
