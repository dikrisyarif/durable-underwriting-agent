from app.guardrails.pii_redactor import redact_pii


def test_redact_indonesian_nik():
    raw = "Nama: Budi Santoso, NIK: 3273011205900001, Status: Tetap"
    redacted = redact_pii(raw)
    assert "3273011205900001" not in redacted
    assert "3273**********01" in redacted


def test_redact_phone_and_email():
    raw = "Hubungi 081234567890 atau +6281987654321, email: budi.santoso@example.co.id"
    redacted = redact_pii(raw)
    assert "081234567890" not in redacted
    assert "+6281987654321" not in redacted
    assert "budi.santoso@example.co.id" not in redacted
    assert redacted.count("[REDACTED_PHONE]") == 2
    assert "[REDACTED_EMAIL]" in redacted


def test_redact_bank_account():
    raw = "Rekening BCA: 1234567890 a/n Budi Santoso"
    redacted = redact_pii(raw)
    assert "1234567890" not in redacted
    assert "[REDACTED_ACCOUNT]" in redacted


def test_redact_empty_string():
    assert redact_pii("") == ""
