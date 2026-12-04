"""Upload validation before any bytes reach OCR or storage.

File extensions and client `Content-Type` headers are never trusted. The
validator inspects magic bytes, enforces the size and page limits, and strips
EXIF metadata from images.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import fitz
from PIL import Image, UnidentifiedImageError


class FileValidationError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class ValidatedFile:
    data: bytes
    mime_type: str
    extension: str
    page_count: int


class FileValidator:
    def __init__(self, max_upload_bytes: int = 10 * 1024 * 1024, max_pdf_pages: int = 30) -> None:
        self._max_upload_bytes = max_upload_bytes
        self._max_pdf_pages = max_pdf_pages

    def validate(self, filename: str, content_type: str | None, data: bytes) -> ValidatedFile:
        del filename, content_type
        if not data:
            raise FileValidationError(400, "The uploaded file is empty")
        if len(data) > self._max_upload_bytes:
            raise FileValidationError(413, "The uploaded file exceeds the 10 MB limit")

        if data.startswith(b"%PDF-"):
            return self._validate_pdf(data)
        if data.startswith(b"\xff\xd8\xff"):
            return self._validate_image(data, mime_type="image/jpeg", extension="jpg")
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return self._validate_image(data, mime_type="image/png", extension="png")

        raise FileValidationError(400, "Only PDF, JPEG and PNG files are accepted")

    def _validate_pdf(self, data: bytes) -> ValidatedFile:
        try:
            document = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise FileValidationError(400, "The PDF could not be read") from exc

        try:
            if document.needs_pass:
                raise FileValidationError(400, "Password-protected PDFs are not accepted")
            if document.page_count < 1:
                raise FileValidationError(400, "The PDF contains no pages")
            if document.page_count > self._max_pdf_pages:
                raise FileValidationError(
                    400,
                    f"PDFs are limited to {self._max_pdf_pages} pages",
                )
            page_count = document.page_count
            stripped = document.tobytes(garbage=3, deflate=True)
        finally:
            document.close()

        return ValidatedFile(
            data=stripped,
            mime_type="application/pdf",
            extension="pdf",
            page_count=page_count,
        )

    def _validate_image(
        self,
        data: bytes,
        *,
        mime_type: str,
        extension: str,
    ) -> ValidatedFile:
        try:
            with Image.open(BytesIO(data)) as image:
                image.load()
                if image.format not in {"JPEG", "PNG"}:
                    raise FileValidationError(400, "Unsupported image encoding")
                width, height = image.size
                if width * height > 50_000_000:
                    raise FileValidationError(400, "The image dimensions are too large")

                cleaned = (
                    image.convert("RGB") if image.format == "JPEG" else image.copy()
                )
                cleaned.info.pop("exif", None)

                output = BytesIO()
                save_options = {"quality": 92} if image.format == "JPEG" else {}
                cleaned.save(output, format=image.format, **save_options)
                stripped = output.getvalue()
        except FileValidationError:
            raise
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise FileValidationError(400, "The image could not be read") from exc

        return ValidatedFile(
            data=stripped,
            mime_type=mime_type,
            extension=extension,
            page_count=1,
        )
