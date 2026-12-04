"""OCR extraction.

Digital text is read directly with PyMuPDF. A page with no usable text is
rendered and passed to the configured OCR backend; Tesseract is the production
backend and fails closed with a 503 if the native binary is unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Protocol

import fitz
from PIL import Image

from app.security.file_validator import ValidatedFile


class OCRUnavailableError(Exception):
    def __init__(self, detail: str = "OCR is unavailable for scanned pages") -> None:
        super().__init__(detail)
        self.status_code = 503
        self.detail = detail


@dataclass(frozen=True)
class OCRResult:
    text: str
    page_count: int
    used_ocr: bool


class OCRBackend(Protocol):
    def extract_image(self, data: bytes) -> str: ...


class TesseractOCRBackend:
    def extract_image(self, data: bytes) -> str:
        try:
            import pytesseract
        except ImportError as exc:
            raise OCRUnavailableError("The Tesseract OCR backend is not installed") from exc

        try:
            with Image.open(BytesIO(data)) as image:
                image.load()
                return str(pytesseract.image_to_string(image))
        except Exception as exc:
            raise OCRUnavailableError("The Tesseract OCR backend is unavailable") from exc


class PDFOCRExtractor:
    def __init__(self, backend: OCRBackend | None = None) -> None:
        self._backend = backend or TesseractOCRBackend()

    def extract(self, file: ValidatedFile) -> OCRResult:
        if file.mime_type == "application/pdf":
            return self._extract_pdf(file)

        text = self._backend.extract_image(file.data)
        return OCRResult(text=text.strip(), page_count=1, used_ocr=True)

    def _extract_pdf(self, file: ValidatedFile) -> OCRResult:
        try:
            document = fitz.open(stream=file.data, filetype="pdf")
        except Exception as exc:
            raise OCRUnavailableError("The PDF could not be opened for OCR") from exc

        try:
            pages: list[str] = []
            used_ocr = False
            for page in document:
                text = str(page.get_text("text")).strip()
                if len(text) < 20:
                    pixmap = page.get_pixmap(dpi=200)
                    text = self._backend.extract_image(pixmap.tobytes("png")).strip()
                    used_ocr = True
                pages.append(text)
        finally:
            document.close()

        return OCRResult(
            text="\n\n".join(pages).strip(),
            page_count=len(pages),
            used_ocr=used_ocr,
        )
