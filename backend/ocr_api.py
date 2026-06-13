"""
Windows OCR API - Use built-in Windows OCR engine (zero installation)
Supports Chinese (zh-Hans-CN) and English recognition
"""
import os
import asyncio
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional

from auth import get_current_user
import models

router = APIRouter()


class OCRRequest(BaseModel):
    image_path: str  # relative path like /uploads/1/xxxx.jpg


class OCRResult(BaseModel):
    text: str
    lines: int


def _run_ocr_sync(image_path: str) -> str:
    """Run Windows OCR in a synchronous context (called from thread)"""
    import asyncio
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.storage import StorageFile
    from winrt.windows.graphics.imaging import BitmapDecoder

    async def _do():
        engine = OcrEngine.try_create_from_language(Language("zh-Hans-CN"))
        if not engine:
            raise RuntimeError("zh-Hans-CN OCR engine not available")
        file = await StorageFile.get_file_from_path_async(os.path.abspath(image_path))
        stream = await file.open_read_async()
        decoder = await BitmapDecoder.create_async(stream)
        software_bitmap = await decoder.get_software_bitmap_async()
        result = await engine.recognize_async(software_bitmap)
        return result.text

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_do())
    finally:
        loop.close()


@router.post("/ocr/recognize")
def recognize_image(
    req: OCRRequest,
    current_user: models.User = Depends(get_current_user)
):
    """
    OCR recognize uploaded image, return recognized text.
    image_path: the relative path returned from /upload/image, e.g. /uploads/1/xxx.jpg
    """
    # Security: only allow accessing files under UPLOAD_DIR
    from main import UPLOAD_DIR
    # image_path like /uploads/2/xxx.png -> need to strip /uploads prefix
    # UPLOAD_DIR points to "uploads" directory, so full path = UPLOAD_DIR/2/xxx.png
    image_path = req.image_path
    if image_path.startswith("/uploads/"):
        rel_path = image_path[len("/uploads/"):]  # -> "2/xxx.png"
    else:
        rel_path = image_path.lstrip("/")
    full_path = os.path.normpath(os.path.join(UPLOAD_DIR, rel_path))

    # Security check: must be under UPLOAD_DIR
    upload_dir_norm = os.path.normpath(UPLOAD_DIR)
    if not full_path.startswith(upload_dir_norm):
        raise HTTPException(status_code=403, detail="No permission to access this file")

    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Image file not found")

    try:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(_run_ocr_sync, full_path)
            text = future.result(timeout=30)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR recognition failed: {str(e)}")

    lines = len([l for l in text.strip().split("\n") if l.strip()])
    return {"text": text.strip(), "lines": lines}
