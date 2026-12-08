"""Grace's review of #33 at 9700432: international phone numbers must not reach a table in clear."""
import pytest

from ingest.redact import redact


@pytest.mark.parametrize("text,expected", [
    ("us phone +1 415 555 0132", "us phone [PHONE]"),
    ("uk phone +44 20 7946 0958", "uk phone [PHONE]"),
    ("intl phone 0011 61 412 345 678", "intl phone [PHONE]"),
    ("call 415-555-0132 today", "call [PHONE] today"),
])
def test_international_phone_numbers_are_redacted(text, expected):
    assert redact(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("acc 1234 5678 9012", "acc [ACCOUNT]"),
    ("0412 345 678", "[PHONE]"),
    ("+61 412 345 678", "[PHONE]"),
    ("date 2026-01-15 balance", "date 2026-01-15 balance"),
    ("6.5% on 300 days", "6.5% on 300 days"),
    ("12 smith street", "[ADDRESS]"),
])
def test_existing_behaviour_unchanged(text, expected):
    assert redact(text) == expected
