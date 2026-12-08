"""Lane A tests, written from src/contract (README rules 1-3, fixtures/expected.json)."""
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from contract.ddl import create_all
from contract.source import Source
from ingest import FileSource, LoadCounts, ingest_line, load, redact
from ingest.cli import main

FIXTURES = Path(__file__).parents[2] / "contract" / "fixtures"
EXPECTED = json.loads((FIXTURES / "expected.json").read_text())


def sha(line: str) -> str:
    return hashlib.sha256(line.strip().encode()).hexdigest()


def turn(**over) -> str:
    base = {
        "turn_id": "X1", "conversation_id": "V9", "customer_id": "C9",
        "event_ts": "2026-06-01T09:00:00Z", "channel": "chat", "speaker": "customer",
        "text": "hello", "schema_version": 1,
    }
    base.update(over)
    return json.dumps(base)


@pytest.fixture
def con():
    c = duckdb.connect()
    create_all(c)
    return c


@pytest.fixture
def fixture_file():
    return FIXTURES / "turns.jsonl"


# ---- fixture ingest: exact expected state ----

def test_file_source_is_a_source(fixture_file):
    s = FileSource(fixture_file)
    assert isinstance(s, Source)
    assert len(list(s.lines())) == 10


def test_fixture_counts(con, fixture_file):
    counts = load(FileSource(fixture_file), con)
    assert counts == LoadCounts(
        landed=8,
        skipped_duplicates=EXPECTED["skipped_duplicates"],
        dead_lettered=len(EXPECTED["dead_letter"]),
    )


def test_fixture_raw_turns(con, fixture_file):
    load(FileSource(fixture_file), con)
    got = dict(con.execute("select turn_id, text_redacted from raw_turns").fetchall())
    assert got == EXPECTED["raw_turns_text_redacted"]


def test_fixture_dead_letter(con, fixture_file):
    load(FileSource(fixture_file), con)
    rows = con.execute("select payload_hash, reason from dead_letter").fetchall()
    assert [r[1] for r in rows] == [d["reason"] for d in EXPECTED["dead_letter"]]
    t010 = [ln for ln in fixture_file.read_text().splitlines() if '"T010"' in ln][0]
    assert rows[0][0] == sha(t010)


def test_landed_ts_is_naive_utc_now(con, fixture_file):
    before = datetime.now(UTC).replace(tzinfo=None)
    load(FileSource(fixture_file), con)
    after = datetime.now(UTC).replace(tzinfo=None)
    for (ts,) in con.execute("select landed_ts from raw_turns").fetchall():
        assert ts.tzinfo is None
        assert before.replace(microsecond=0) <= ts <= after


def test_raw_turns_columns(con):
    ingest_line(turn(event_ts="2026-06-01T10:00:00+10:00"), con)
    row = con.execute(
        "select conversation_id, customer_id, event_ts, channel, speaker, payload_hash from raw_turns"
    ).fetchone()
    assert row[:2] == ("V9", "C9")
    assert row[2] == datetime(2026, 6, 1, 0, 0, 0)  # normalised to UTC
    assert row[3:5] == ("chat", "customer")
    assert row[5] == sha(turn(event_ts="2026-06-01T10:00:00+10:00"))


def test_rerun_same_file_is_noop(con, fixture_file):
    load(FileSource(fixture_file), con)
    snap = con.execute("select * from raw_turns order by turn_id").fetchall()
    dl = con.execute("select * from dead_letter").fetchall()
    counts = load(FileSource(fixture_file), con)
    assert counts == LoadCounts(landed=0, skipped_duplicates=9, dead_lettered=1)
    assert con.execute("select * from raw_turns order by turn_id").fetchall() == snap
    assert con.execute("select * from dead_letter").fetchall() == dl  # no failure, no new row


# ---- rejection ----

def test_invalid_json(con):
    r = ingest_line("{not json", con)
    assert r == "dead_lettered"
    assert con.execute("select reason, payload_hash from dead_letter").fetchall() == [
        ("invalid_json", sha("{not json"))
    ]
    assert con.execute("select count(*) from raw_turns").fetchone()[0] == 0


def test_schema_invalid_variants(con):
    bad = [turn(channel="sms"), turn(extra_field=1), turn(event_ts="2026-06-01T09:00:00"), "[1,2]"]
    for line in bad:
        assert ingest_line(line, con) == "dead_lettered"
    reasons = {r[0] for r in con.execute("select reason from dead_letter").fetchall()}
    assert reasons == {"schema_invalid"}


def test_payload_hash_ignores_surrounding_whitespace(con):
    line = turn()
    ingest_line("  " + line + "\n", con)
    assert con.execute("select payload_hash from raw_turns").fetchone()[0] == sha(line)
    assert ingest_line(line, con) == "skipped"


def test_blank_lines_ignored(con):
    assert load(_ListSource(["", "   ", turn()]), con) == LoadCounts(1, 0, 0)


# ---- duplicates / conflict ----

def test_turn_id_conflict_first_wins(con):
    first, second = turn(text="first"), turn(text="second")
    assert ingest_line(first, con) == "landed"
    assert ingest_line(second, con) == "dead_lettered"
    assert con.execute("select text_redacted from raw_turns").fetchall() == [("first",)]
    assert con.execute("select reason, payload_hash from dead_letter").fetchall() == [
        ("turn_id_conflict", sha(second))
    ]
    assert ingest_line(second, con) == "dead_lettered"  # repeated bad line must not raise
    assert con.execute("select count(*) from dead_letter").fetchone()[0] == 1


def test_duplicate_within_batch_skipped(con):
    assert load(_ListSource([turn(), turn()]), con) == LoadCounts(1, 1, 0)


# ---- per-line use (lane C replayer) ----

class _ListSource:
    name = "list"

    def __init__(self, lines):
        self._lines = lines

    def lines(self):
        yield from self._lines


def test_per_line_equals_per_file(fixture_file):
    a, b = duckdb.connect(), duckdb.connect()
    create_all(a)
    create_all(b)
    load(FileSource(fixture_file), a)
    total = LoadCounts(0, 0, 0)
    for ln in fixture_file.read_text().splitlines():
        c = load(_ListSource([ln]), b)
        total = LoadCounts(
            total.landed + c.landed,
            total.skipped_duplicates + c.skipped_duplicates,
            total.dead_lettered + c.dead_lettered,
        )
    q = "select turn_id, text_redacted from raw_turns order by turn_id"
    assert a.execute(q).fetchall() == b.execute(q).fetchall()
    assert total == LoadCounts(8, 1, 1)


# ---- redaction ----

@pytest.mark.parametrize("text,expected", [
    ("call 0412 345 678 now", "call [PHONE] now"),
    ("call 0412345678", "call [PHONE]"),
    ("call +61 412 345 678.", "call [PHONE]."),
    ("office (02) 9876 5432", "office [PHONE]"),
    ("mail jo.citizen@example.com please", "mail [EMAIL] please"),
    ("I live at 12 Smith Street, Sydney", "I live at [ADDRESS], Sydney"),
    ("unit 4/88 Park Road", "unit [ADDRESS]"),
    ("my account is 12345678", "my account is [ACCOUNT]"),
    ("acc 1234 5678 9012 ok", "acc [ACCOUNT] ok"),
    ("nothing sensitive, rate 6.5% on 300 days", "nothing sensitive, rate 6.5% on 300 days"),
])
def test_redact(text, expected):
    assert redact(text) == expected


def test_redact_before_write(con):
    ingest_line(turn(text="mail a@b.co or 0412 345 678 at 5 High Street, acct 123456789"), con)
    text = con.execute("select text_redacted from raw_turns").fetchone()[0]
    assert text == "mail [EMAIL] or [PHONE] at [ADDRESS], acct [ACCOUNT]"


def test_no_raw_pii_anywhere_in_db(con, fixture_file):
    load(FileSource(fixture_file), con)
    blob = str(con.execute("select * from raw_turns").fetchall())
    assert "0412" not in blob and "example.com" not in blob


# ---- CLI ----

def test_cli(tmp_path, fixture_file, capsys):
    db = tmp_path / "t.duckdb"
    assert main(["--file", str(fixture_file), "--db", str(db)]) == 0
    assert "landed=8" in capsys.readouterr().out
    c = duckdb.connect(str(db))
    assert c.execute("select count(*) from raw_turns").fetchone()[0] == 8
    c.close()
    assert main(["--file", str(fixture_file), "--db", str(db)]) == 0
    assert "landed=0" in capsys.readouterr().out
