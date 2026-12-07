"""Lane C tests, written from the contract (README rules 4-7) before implementation."""
import csv
import json
import random
import time
from pathlib import Path

import duckdb
import pytest

from contract import RawTurn, Source, UserMemory
from contract.ddl import create_all

from memory import apply_turn, build_all, build_memory
from memory.replayer import Replayer

FIX = Path(__file__).parents[2] / "contract" / "fixtures"
EXPECTED = {m["customer_id"]: m for m in json.loads((FIX / "expected.json").read_text())["user_memory"]}


def load_turns() -> list[RawTurn]:
    with (FIX / "raw_turns.csv").open() as f:
        return [RawTurn(**{k: v for k, v in r.items() if k != "payload_hash"}) for r in csv.DictReader(f)]


def by_customer(turns):
    out: dict[str, list[RawTurn]] = {}
    for t in turns:
        out.setdefault(t.customer_id, []).append(t)
    return out


def dump(m: UserMemory) -> dict:
    return m.model_dump(mode="json")


def incremental(turns, twice=False):
    m, seen = None, set()
    for t in turns:
        m = apply_turn(m, t, seen)
        seen.add(t.turn_id)
        if twice:
            m = apply_turn(m, t, seen)
    return m


def test_apply_twice_without_seen_is_idempotent_inside_window():
    turns = by_customer(load_turns())["C001"][:5]
    m = incremental(turns)
    assert dump(apply_turn(m, turns[-1])) == dump(m)


@pytest.mark.parametrize("cid", sorted(EXPECTED))
def test_batch_matches_expected(cid):
    assert dump(build_memory(by_customer(load_turns())[cid])) == EXPECTED[cid]


@pytest.mark.parametrize("cid", sorted(EXPECTED))
def test_incremental_file_order(cid):
    assert dump(incremental(by_customer(load_turns())[cid])) == EXPECTED[cid]


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize("cid", sorted(EXPECTED))
def test_incremental_shuffled(cid, seed):
    turns = list(by_customer(load_turns())[cid])
    random.Random(seed).shuffle(turns)
    assert dump(incremental(turns)) == EXPECTED[cid]
    assert dump(build_memory(turns)) == EXPECTED[cid]


@pytest.mark.parametrize("cid", sorted(EXPECTED))
def test_apply_twice_is_idempotent(cid):
    assert dump(incremental(by_customer(load_turns())[cid], twice=True)) == EXPECTED[cid]


def test_apply_returns_new_object_and_does_not_mutate():
    turns = by_customer(load_turns())["C001"]
    m = incremental(turns[:3])
    before = dump(m)
    m2 = apply_turn(m, turns[3])
    assert dump(m) == before and m2 is not m


def test_late_turn_older_than_window_goes_to_summary():
    turns = by_customer(load_turns())["C001"]
    late = next(t for t in turns if t.turn_id == "T008")
    rest = [t for t in turns if t is not late]
    m = apply_turn(incremental(rest), late)
    assert [r.turn_id for r in m.recent_turns] == ["T003", "T004", "T005"]
    assert m.history_summary.intent_counts["rate"] == 1


def test_wrong_customer_rejected():
    t = by_customer(load_turns())
    m = incremental(t["C001"])
    with pytest.raises(ValueError):
        apply_turn(m, t["C002"][0])


def test_empty_batch_rejected():
    with pytest.raises(ValueError):
        build_memory([])


def test_seen_turn_ids_skip_old_duplicate():
    turns = by_customer(load_turns())["C001"]
    m = incremental(turns)
    assert dump(apply_turn(m, turns[0], seen={t.turn_id for t in turns})) == dump(m)


def test_build_all_from_duckdb():
    con = duckdb.connect()
    create_all(con)
    for t in load_turns():
        con.execute(
            "insert into raw_turns (turn_id, conversation_id, customer_id, event_ts, landed_ts, channel, speaker, text_redacted, payload_hash)"
            " values (?,?,?,?,?,?,?,?,?)",
            [t.turn_id, t.conversation_id, t.customer_id, t.event_ts, t.landed_ts, t.channel, t.speaker, t.text_redacted, "h" + t.turn_id],
        )
    result = build_all(con)
    assert {c: dump(m) for c, m in result.items()} == EXPECTED


def test_replayer_yields_lines_in_order(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text('{"a":1}\n{"a":2}\n\n{"a":3}\n')
    r = Replayer(p)
    assert isinstance(r, Source)
    assert list(r.lines()) == ['{"a":1}', '{"a":2}', '{"a":3}']


def test_replayer_honours_delay(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("x\ny\nz\n")
    sleeps = []
    assert list(Replayer(p, delay=0.5, sleep=sleeps.append).lines()) == ["x", "y", "z"]
    assert sleeps == [0.5, 0.5]  # between lines, not before the first or after the last


def test_replayer_default_no_delay(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("x\ny\n")
    start = time.monotonic()
    list(Replayer(p).lines())
    assert time.monotonic() - start < 0.5


def test_replayer_does_not_validate(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text("not json\n")
    assert list(Replayer(p).lines()) == ["not json"]


def test_batch_ignores_duplicate_turn_ids():
    turns = by_customer(load_turns())["C001"]
    assert dump(build_memory(turns + turns)) == EXPECTED["C001"]


def test_batch_rejects_mixed_customers():
    with pytest.raises(ValueError):
        build_memory(load_turns())
