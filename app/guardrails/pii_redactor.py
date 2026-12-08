import re


def redact_pii(text: str) -> str:
    """Mask sensitive Indonesian PII (NIK, phone, email, account numbers) before logging."""
    if not text:
        return text

    text = re.sub(r"\b(\d{4})\d{10}(\d{2})\b", r"\1**********\2", text)
    text = re.sub(r"\b(\+62|62|0)8\d{7,11}\b", "[REDACTED_PHONE]", text)
    text = re.sub(r"\b[\w\.-]+@[\w\.-]+\.\w+\b", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\b\d{10,15}\b", "[REDACTED_ACCOUNT]", text)

    return text
