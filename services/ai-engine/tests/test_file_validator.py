from io import BytesIO

import fitz
import pytest
from PIL import Image

from app.security.file_validator import FileValidationError, FileValidator


def test_valid_pdf_is_accepted_and_page_count_is_reported() -> None:
    document = fitz.open()
    for index in range(3):
        page = document.new_page()
        page.insert_text((72, 72), f"FIR page {index + 1}")
    data = document.tobytes()
    document.close()

    validated = FileValidator().validate("fir.pdf", "text/plain", data)

    assert validated.mime_type == "application/pdf"
    assert validated.extension == "pdf"
    assert validated.page_count == 3


def test_executable_renamed_to_pdf_is_rejected_by_magic_bytes() -> None:
    with pytest.raises(FileValidationError) as error:
        FileValidator().validate("fir.pdf", "application/pdf", b"MZ\x90\x00script")

    assert error.value.status_code == 400


def test_oversized_file_is_rejected() -> None:
    data = b"%PDF-1.4\n" + b"A" * (10 * 1024 * 1024)

    with pytest.raises(FileValidationError) as error:
        FileValidator().validate("fir.pdf", "application/pdf", data)

    assert error.value.status_code == 413


def test_pdf_over_thirty_pages_is_rejected() -> None:
    document = fitz.open()
    for index in range(31):
        page = document.new_page()
        page.insert_text((72, 72), f"FIR page {index + 1}")
    data = document.tobytes()
    document.close()

    with pytest.raises(FileValidationError) as error:
        FileValidator().validate("fir.pdf", "application/pdf", data)

    assert error.value.status_code == 400
    assert "30 pages" in error.value.detail


def test_jpeg_exif_is_stripped() -> None:
    image = Image.new("RGB", (20, 20), "white")
    exif = Image.Exif()
    exif[0x010F] = "Sensitive Camera"
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    assert "Sensitive Camera" in buffer.getvalue().decode("latin-1", errors="ignore")

    validated = FileValidator().validate("photo.jpg", "image/jpeg", buffer.getvalue())

    assert validated.mime_type == "image/jpeg"
    assert validated.extension == "jpg"
    with Image.open(BytesIO(validated.data)) as stripped:
        assert len(stripped.getexif()) == 0
