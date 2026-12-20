"""Audit endpoints."""
import io
import logging
import uuid
from pathlib import PurePath
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.database import repository
from app.schemas.audit import MAX_TEXT_LENGTH, AuditResult, TextAuditRequest
from app.schemas.dashboard import HistoryResponse
from app.services import ai, ocr_service
from app.services.ai.base import AIError
from app.services.audit_service import UnreadableAd, run_audit

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.post("/text", response_model=AuditResult)
async def audit_text(body: TextAuditRequest):
    try:
        result = await run_audit(body.text, use_ai=body.use_ai, check_links=body.check_links,
                                 inspect_link_content=body.inspect_link_content)
    except UnreadableAd as error:
        raise HTTPException(422, str(error)) from error
    return await run_in_threadpool(repository.save_audit, result)


def _as_jpeg(image: Image.Image) -> bytes:
    copy = image.copy()
    copy.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    copy.save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


@router.post("/image", response_model=AuditResult)
async def audit_image(file: UploadFile = File(...), use_ai: bool = Form(False), use_vision: bool = Form(False),
                      check_links: bool = Form(True), inspect_link_content: bool = Form(False)):
    settings = get_settings()
    if PurePath(file.filename or "").suffix.lower() not in ocr_service.ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Unsupported file type. Upload a PNG, JPG, JPEG or WEBP image.")
    data = await file.read(settings.max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"The image is larger than {settings.max_upload_bytes // (1024 * 1024)} MB.")
    try:
        image = await run_in_threadpool(ocr_service.load_image, data)
    except ocr_service.InvalidImage as error:
        raise HTTPException(415, str(error)) from error

    jpeg = await run_in_threadpool(_as_jpeg, image)
    ocr_error = None
    try:
        ocr = await run_in_threadpool(ocr_service.extract_text, image)
    except ocr_service.OCRUnavailable as error:
        ocr, ocr_error = None, str(error)

    text = ocr["text"].strip() if ocr else ""
    if not text:
        provider = ai.get_ai_provider() if use_vision else None
        if provider:  # OCR found nothing: let the vision model read the picture
            try:
                text = (await provider.analyze_image(jpeg, "image/jpeg", "")).extracted_text.strip()
            except AIError as error:
                log.warning("Vision text extraction failed: %s", error)
        if not text:
            if ocr_error:
                raise HTTPException(503, ocr_error)
            raise HTTPException(422, "No readable text was found. Try a sharper image or paste the text instead.")
        ocr = {"engine": "gemini-vision", "width": image.width, "height": image.height,
               "mean_confidence": 0.0, "lines": [], "text": text}

    try:
        result = await run_audit(text[:MAX_TEXT_LENGTH], use_ai=use_ai, ocr=ocr,
                                 vision=(jpeg, "image/jpeg") if use_vision else None,
                                 check_links=check_links, inspect_link_content=inspect_link_content)
    except UnreadableAd as error:
        raise HTTPException(422, str(error)) from error

    name = f"{uuid.uuid4().hex}.jpg"  # never use the uploaded file name as a path
    (repository.uploads_dir() / name).write_bytes(jpeg)
    return await run_in_threadpool(repository.save_audit, result, name)


@router.get("/history", response_model=HistoryResponse)
def history(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
            risk: Literal["low", "medium", "high"] | None = None):
    total, items = repository.list_audits(limit, offset, risk)
    return {"total": total, "items": items}


@router.get("/{audit_id}", response_model=AuditResult)
def get_audit(audit_id: int):
    result = repository.get_audit(audit_id)
    if result is None:
        raise HTTPException(404, "Audit not found.")
    return result


@router.get("/{audit_id}/image")
def get_audit_image(audit_id: int):
    name = repository.get_image_file(audit_id)
    path = repository.uploads_dir() / name if name else None
    if path is None or not path.is_file():
        raise HTTPException(404, "This audit has no stored image.")
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/{audit_id}", status_code=204)
def delete_audit(audit_id: int):
    if not repository.delete_audit(audit_id):
        raise HTTPException(404, "Audit not found.")
