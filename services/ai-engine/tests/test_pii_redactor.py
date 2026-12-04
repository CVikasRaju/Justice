from app.security.pii_redactor import PIIRedactor


def test_redacts_all_sensitive_identifiers_and_rehydrates() -> None:
    text = (
        "Aadhaar 2345 6789 0123, PAN ABCDE1234F, phone +91 9876543210, "
        "email victim@example.com. Shri Ravi Kumar filed the complaint.\n"
        "Address: 12 MG Road, Bengaluru 560001"
    )
    redactor = PIIRedactor()
    result = redactor.redact(text)

    for raw in (
        "2345 6789 0123",
        "ABCDE1234F",
        "+91 9876543210",
        "victim@example.com",
        "Shri Ravi Kumar",
        "12 MG Road",
    ):
        assert raw not in result.redacted_text

    for placeholder in (
        "[AADHAAR_1]",
        "[PAN_1]",
        "[PHONE_1]",
        "[EMAIL_1]",
        "[PERSON_1]",
        "[ADDRESS_1]",
    ):
        assert placeholder in result.redacted_text

    assert result.rehydrate(result.redacted_text) == text


def test_aadhaar_contiguous_after_context_words_is_redacted() -> None:
    result = PIIRedactor().redact(
        "Aadhaar number is 123456789012 and UID: 1111 2222 3333"
    )

    assert "123456789012" not in result.redacted_text
    assert "1111 2222 3333" not in result.redacted_text
    assert "[AADHAAR_1]" in result.redacted_text
    assert "[AADHAAR_2]" in result.redacted_text


def test_bank_account_and_ifsc_are_redacted_without_swallowing_aadhaar() -> None:
    text = "A/c 123456789012 at IFSC HDFC0001234, Aadhaar 1111 2222 3333"
    result = PIIRedactor().redact(text)

    assert "123456789012" not in result.redacted_text
    assert "HDFC0001234" not in result.redacted_text
    assert "1111 2222 3333" not in result.redacted_text
    assert "[BANK_ACCOUNT_1]" in result.redacted_text
    assert "[IFSC_1]" in result.redacted_text
    assert "[AADHAAR_1]" in result.redacted_text


def test_redact_many_uses_unique_tokens_across_texts() -> None:
    redactor = PIIRedactor()
    first, second = redactor.redact_many(
        ["Call +91 9876543210", "Email victim@example.com"]
    )

    assert "[PHONE_1]" in first.redacted_text
    assert "[EMAIL_1]" in second.redacted_text
    assert first.mapping["[PHONE_1]"] == "+91 9876543210"
    assert second.mapping["[EMAIL_1]"] == "victim@example.com"
    assert set(first.mapping).isdisjoint(set(second.mapping))
