import uuid
from pathlib import Path

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.routes.auth_routes import current_user

router = APIRouter(prefix="/documents", tags=["Invoice Documents"], dependencies=[Depends(current_user)])

UPLOAD_DIR = Path("uploads")
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post("/upload")
async def upload_invoice(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    # Read at most one byte over the limit, enough to detect oversize files
    content = await file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File size must be 5 MB or less")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file")

    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported")
            page_texts = [page.get_text() for page in pdf]
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Unable to read this PDF")

    # Check the page text itself, before any page headers are added
    if not any(text.strip() for text in page_texts):
        raise HTTPException(status_code=422, detail="No readable text found. This may be a scanned PDF.")

    extracted_text = "".join(
        f"\n--- Page {number} ---\n{text}" for number, text in enumerate(page_texts, start=1)
    )

    UPLOAD_DIR.mkdir(exist_ok=True)
    saved_as = f"{uuid.uuid4()}.pdf"
    (UPLOAD_DIR / saved_as).write_bytes(content)

    return {
        "message": "Invoice PDF uploaded successfully",
        "filename": file.filename,
        "saved_as": saved_as,
        "pages": len(page_texts),
        "extracted_text": extracted_text,
    }
