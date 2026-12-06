"""Real native-OCR test.

The synthetic notice is drawn in memory with Pillow; nothing is read from disk.
When the native `tesseract` binary is absent the module skips locally, but the
container test image sets REQUIRE_TESSERACT=1 so a missing binary or language
pack fails the build instead of silently skipping.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.ocr.extractor import PDFOCRExtractor, TesseractOCRBackend
from app.security.file_validator import FileValidator


def _tesseract_available() -> bool:
    return (
        importlib.util.find_spec("pytesseract") is not None
        and shutil.which("tesseract") is not None
    )


if not _tesseract_available() and os.environ.get("REQUIRE_TESSERACT") == "1":
    raise RuntimeError(
        "REQUIRE_TESSERACT=1 but the native tesseract binary or pytesseract "
        "is unavailable"
    )

pytestmark = pytest.mark.skipif(
    not _tesseract_available(),
    reason="native tesseract binary is not installed on this host",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    )
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # pragma: no cover - very old Pillow
        return ImageFont.load_default()


def _scanned_notice_png() -> bytes:
    image = Image.new("RGB", (1600, 520), "white")
    draw = ImageDraw.Draw(image)
    font = _font(72)
    draw.text((60, 70), "LEGAL NOTICE", fill="black", font=font)
    draw.text((60, 190), "SECTION 138", fill="black", font=font)
    draw.text((60, 310), "NEGOTIABLE INSTRUMENTS", fill="black", font=font)

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_tesseract_reads_a_synthetic_scanned_legal_notice() -> None:
    extracted = TesseractOCRBackend().extract_image(_scanned_notice_png())
    normalized = " ".join(extracted.upper().split())

    assert "LEGAL NOTICE" in normalized
    assert "138" in normalized
    assert "NEGOTIABLE" in normalized


def test_image_upload_is_routed_through_native_ocr() -> None:
    validated = FileValidator().validate(
        "legal-notice.png",
        "image/png",
        _scanned_notice_png(),
    )

    result = PDFOCRExtractor().extract(validated)
    normalized = " ".join(result.text.upper().split())

    assert result.used_ocr is True
    assert result.page_count == 1
    assert "LEGAL NOTICE" in normalized


@pytest.mark.skipif(
    os.environ.get("REQUIRE_TESSERACT") != "1",
    reason="language packs are enforced in the container test image",
)
def test_english_hindi_and_kannada_language_packs_are_installed() -> None:
    import pytesseract

    languages = set(pytesseract.get_languages(config=""))
    assert {"eng", "hin", "kan"} <= languages
