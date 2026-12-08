"""Review fixes (PR #33): redaction false positives/negatives, robustness of line handling."""
import hashlib

import duckdb
import pytest

from contract.ddl import create_all
from ingest import FileSource, LoadCounts, ingest_line, load, redact


@pytest.fixture
def con():
    c = duckdb.connect()
    create_all(c)
    return c


def _turn_json(text="hi", turn_id="R1"):
    import json
    return json.dumps({
        "turn_id": turn_id, "conversation_id": "V", "customer_id": "C",
        "event_ts": "2026-06-01T09:00:00Z", "channel": "chat", "speaker": "customer",
        "text": text, "schema_version": 1,
    })


# 1. dates and amounts untouched
@pytest.mark.parametrize("text", [
    "on 2026-07-01 please",
    "at 2026-06-01 09:00 sharp",
    "due 01 07 2026",
    "a loan of $10000000",
    "rate 12345678.90 total",
    "I owe $450,000",
    "paid 05-06-2026 10:30",
])
def test_dates_and_amounts_unchanged(text):
    assert redact(text) == text


# 2. cards / accounts / bank shape
@pytest.mark.parametrize("text,expected", [
    ("card 4111111111111111 ok", "card [ACCOUNT] ok"),
    ("card 4111 1111 1111 1111 ok", "card [ACCOUNT] ok"),
    ("card 4111-1111-1111-1111 ok", "card [ACCOUNT] ok"),
    ("acct 1234567890123456789", "acct [ACCOUNT]"),
])
def test_card_and_account_runs(text, expected):
    assert redact(text) == expected


@pytest.mark.parametrize("text", [
    "BSB 062-000 account 12345678",
    "BSB 062000 acc no. 12345678",
    "BSB: 123-456, Account: 1234567",
    "bsb 000-000 account 00000000",
])
def test_bank_shape(text):
    out = redact(text)
    assert "[ACCOUNT]" in out
    assert "[PHONE]" not in out
    assert not any(ch.isdigit() for ch in out)


# 3. addresses
@pytest.mark.parametrize("text,expected", [
    ("at 7 O'Connor Road now", "at [ADDRESS] now"),
    ("12 McDonald Street", "[ADDRESS]"),
    ("12 smith st", "[ADDRESS]"),
    ("12 SMITH STREET", "[ADDRESS]"),
    ("3 Mary-Anne Close", "[ADDRESS]"),
    ("5 Mount Pleasant Terrace", "[ADDRESS]"),
    ("1 Pacific Hwy", "[ADDRESS]"),
    ("9 Bell Ave", "[ADDRESS]"),
    ("22 Kings Way", "[ADDRESS]"),
    ("12 Smith Street, Newtown NSW 2042", "[ADDRESS]"),
    ("12 Smith Street, Sydney", "[ADDRESS], Sydney"),
    ("lives at 4 High Rd, Box Hill VIC 3128. Thanks", "lives at [ADDRESS]. Thanks"),
])
def test_addresses(text, expected):
    assert redact(text) == expected


def test_address_false_positive_guard():
    assert redact("fixed for 2 Years Drive") == "fixed for 2 Years Drive"


# 4. undecodable bytes
def test_undecodable_bytes_dead_lettered(tmp_path, con):
    bad = b"\xff\xfe not utf8 {"
    f = tmp_path / "t.jsonl"
    f.write_bytes(bad + b"\n" + _turn_json().encode() + b"\n")
    assert load(FileSource(f), con) == LoadCounts(landed=1, skipped_duplicates=0, dead_lettered=1)
    assert con.execute("select reason, payload_hash from dead_letter").fetchall() == [
        ("invalid_json", hashlib.sha256(bad).hexdigest())
    ]


# 5. blank lines ignored in ingest_line
@pytest.mark.parametrize("line", ["", "   ", "\n", " \t\r\n"])
def test_blank_line_ignored(con, line):
    assert ingest_line(line, con) == "ignored"
    assert con.execute("select count(*) from raw_turns").fetchone()[0] == 0
    assert con.execute("select count(*) from dead_letter").fetchone()[0] == 0


# 6. recursion
def test_deeply_nested_json_is_invalid_json(con):
    line = "[" * 200000
    assert ingest_line(line, con) == "dead_lettered"
    assert con.execute("select reason from dead_letter").fetchall() == [("invalid_json",)]


# 7. BOM
def test_bom_stripped(tmp_path, con):
    f = tmp_path / "bom.jsonl"
    line = _turn_json()
    f.write_bytes(b"\xef\xbb\xbf" + line.encode() + b"\n")
    assert load(FileSource(f), con) == LoadCounts(1, 0, 0)
    assert con.execute("select payload_hash from raw_turns").fetchone()[0] == hashlib.sha256(
        line.encode()
    ).hexdigest()
