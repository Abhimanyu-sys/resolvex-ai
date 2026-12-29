from __future__ import annotations

import io
import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
ALLOWED_DOCUMENTS = {
    "application/pdf": {".pdf"},
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
}


def validate_document(filename: str, content_type: str | None, content: bytes) -> tuple[str, str]:
    suffix = Path(filename).suffix.lower()
    mime_type = (content_type or "").lower().split(";")[0].strip()
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Document exceeds the 10 MB limit")
    if not content:
        raise HTTPException(status_code=422, detail="Document is empty")
    if mime_type not in ALLOWED_DOCUMENTS or suffix not in ALLOWED_DOCUMENTS[mime_type]:
        raise HTTPException(status_code=415, detail="Only PDF, PNG and JPEG documents are supported")
    valid_signature = (
        (mime_type == "application/pdf" and content.startswith(b"%PDF-"))
        or (mime_type == "image/png" and content.startswith(b"\x89PNG\r\n\x1a\n"))
        or (mime_type == "image/jpeg" and content.startswith(b"\xff\xd8\xff"))
    )
    if not valid_signature:
        raise HTTPException(status_code=415, detail="File content does not match its declared document type")
    return suffix, mime_type


def extract_document_text(content: bytes, mime_type: str) -> tuple[str, str, str | None]:
    if mime_type == "application/pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content), strict=True)
            if reader.is_encrypted:
                return "", "manual_review_required", "Encrypted PDFs are not processed automatically"
            text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
            if text:
                return text[:100_000], "text_extracted", None
            return "", "manual_review_required", "PDF contains no extractable text; scanned-PDF OCR is not configured"
        except Exception:
            return "", "manual_review_required", "PDF could not be safely parsed; manual review is required"

    try:
        from PIL import Image
        import pytesseract

        image = Image.open(io.BytesIO(content))
        image.verify()
        image = Image.open(io.BytesIO(content)).convert("RGB")
        text = pytesseract.image_to_string(image).strip()
        if text:
            return text[:100_000], "text_extracted", None
        return "", "manual_review_required", "OCR returned no text; manual review is required"
    except ImportError:
        return "", "manual_review_required", "Install Pillow, pytesseract and the Tesseract system binary to enable image OCR"
    except Exception:
        return "", "manual_review_required", "Image OCR could not be completed; manual review is required"


def persist_document(content: bytes, suffix: str, case_id: int, upload_root: Path) -> Path:
    case_directory = upload_root / f"case_{case_id}"
    case_directory.mkdir(parents=True, exist_ok=True)
    destination = case_directory / f"{uuid.uuid4().hex}{suffix}"
    with destination.open("xb") as handle:
        handle.write(content)
    return destination
