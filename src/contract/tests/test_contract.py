"""The contract checks itself: fixtures, expected results and rules agree."""
import csv
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import duckdb
import pytest
from pydantic import ValidationError

from contract import TurnEvent, UserMemory, fmt_ts
from contract.ddl import create_all
from contract.intent import classify

FIX = Path(__file__).parents[1] / "fixtures"
EXPECTED = json.loads((FIX / "expected.json").read_text())
LINES = (FIX / "turns.jsonl").read_text().splitlines()


def parse(line: str) -> TurnEvent:
    return TurnEvent.model_validate_json(line)


def test_fixture_has_ten_lines_eight_valid_unique():
    valid = []
    for line in LINES:
        try:
            valid.append(parse(line))
        except ValidationError:
            pass
    assert len(LINES) == 10
    assert len(valid) == 9  # includes the exact duplicate
    assert len({e.turn_id for e in valid}) == 8


def test_malformed_line_is_missing_customer_id():
    with pytest.raises(ValidationError, match="customer_id"):
        parse(LINES[-1])


@pytest.mark.parametrize("patch,field", [
    ({"speaker": "robot"}, "speaker"),
    ({"channel": "fax"}, "channel"),
    ({"event_ts": "not-a-time"}, "event_ts"),
    ({"event_ts": "2026-06-01T09:00:00"}, "event_ts"),  # naive timestamps rejected
    ({"schema_version": 2}, "schema_version"),
    ({"intent": "rate"}, "intent"),  # derived fields never in input
])
def test_schema_rejects(patch, field):
    d = json.loads(LINES[0]) | patch
    with pytest.raises(ValidationError, match=field):
        TurnEvent.model_validate(d)


def test_event_ts_normalised_to_utc():
    d = json.loads(LINES[0]) | {"event_ts": "2026-06-01T19:00:00+10:00"}
    assert TurnEvent.model_validate(d).event_ts == datetime(2026, 6, 1, 9, tzinfo=timezone.utc)


def test_fmt_ts_aware_and_naive():
    assert fmt_ts(datetime(2026, 6, 1, 9, 0, 5)) == "2026-06-01T09:00:05Z"
    aware = datetime(2026, 6, 1, 19, tzinfo=timezone(timedelta(hours=10)))
    assert fmt_ts(aware) == "2026-06-01T09:00:00Z"


def test_intent_rules_match_expected():
    texts = EXPECTED["raw_turns_text_redacted"]
    assert {t: classify(x) for t, x in texts.items()} == EXPECTED["fct_turn_intent"]


def test_intent_whole_word_and_default():
    assert classify("Please REFINANCE my loan") == "refinance"
    assert classify("the balanced view") == "other"
    assert classify("") == "other"


def test_expected_user_memory_matches_model():
    for row in EXPECTED["user_memory"]:
        assert UserMemory.model_validate(row).model_dump(mode="json") == row


def test_raw_turns_csv_loads_into_ddl():
    con = duckdb.connect()
    create_all(con)
    create_all(con)  # idempotent
    con.execute(f"INSERT INTO raw_turns SELECT * FROM read_csv('{FIX / 'raw_turns.csv'}', header=true)")
    rows = dict(con.execute("SELECT turn_id, text_redacted FROM raw_turns").fetchall())
    assert rows == EXPECTED["raw_turns_text_redacted"]
    with (FIX / "raw_turns.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 8
