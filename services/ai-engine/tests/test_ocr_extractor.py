from io import BytesIO

import fitz
from PIL import Image

from app.ocr.extractor import PDFOCRExtractor
from app.security.file_validator import FileValidator


class FakeOCR:
    def __init__(self, text: str = "SCANNED PAGE") -> None:
        self.text = text
        self.calls = 0

    def extract_image(self, data: bytes) -> str:
        del data
        self.calls += 1
        return self.text


def _pdf(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def test_digital_pdf_is_extracted_without_calling_ocr() -> None:
    backend = FakeOCR()
    validated = FileValidator().validate(
        "fir.pdf",
        "application/pdf",
        _pdf("First information report about cheating"),
    )
    result = PDFOCRExtractor(backend).extract(validated)

    assert "First information report" in result.text
    assert result.used_ocr is False
    assert backend.calls == 0


def test_blank_scanned_page_falls_back_to_ocr() -> None:
    backend = FakeOCR("This scanned FIR page was OCR decoded")
    validated = FileValidator().validate("scan.pdf", "application/pdf", _pdf(""))
    result = PDFOCRExtractor(backend).extract(validated)

    assert result.text == "This scanned FIR page was OCR decoded"
    assert result.used_ocr is True
    assert backend.calls == 1


def test_image_uses_ocr_backend() -> None:
    backend = FakeOCR("Image FIR text")
    image = Image.new("RGB", (20, 20), "white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    validated = FileValidator().validate("photo.png", "image/png", buffer.getvalue())

    result = PDFOCRExtractor(backend).extract(validated)

    assert result.text == "Image FIR text"
    assert result.used_ocr is True
    assert backend.calls == 1
