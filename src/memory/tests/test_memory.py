"""Lane C tests, written from the contract (README rules 4-7) before implementation."""
import csv
import itertools
import json
from datetime import datetime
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
        m = apply_turn(m, t, seen=seen)
        seen.add(t.turn_id)
        if twice:
            m = apply_turn(m, t, seen=seen)
    return m


def test_apply_twice_without_seen_is_idempotent_inside_window():
    turns = by_customer(load_turns())["C001"][:5]
    m = incremental(turns)
    assert dump(apply_turn(m, turns[-1], seen=set())) == dump(m)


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
def test_apply_twice_with_seen_is_idempotent(cid):
    assert dump(incremental(by_customer(load_turns())[cid], twice=True)) == EXPECTED[cid]


def test_apply_returns_new_object_and_does_not_mutate():
    turns = by_customer(load_turns())["C001"]
    m = incremental(turns[:3])
    before = dump(m)
    m2 = apply_turn(m, turns[3], seen=set())
    assert dump(m) == before and m2 is not m


def test_late_turn_older_than_window_goes_to_summary():
    turns = by_customer(load_turns())["C001"]
    late = next(t for t in turns if t.turn_id == "T008")
    rest = [t for t in turns if t is not late]
    m = apply_turn(incremental(rest), late, seen=set())
    assert [r.turn_id for r in m.recent_turns] == ["T003", "T004", "T005"]
    assert m.history_summary.intent_counts["rate"] == 1


def test_wrong_customer_rejected():
    t = by_customer(load_turns())
    m = incremental(t["C001"])
    with pytest.raises(ValueError):
        apply_turn(m, t["C002"][0], seen=set())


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
    assert list(r.lines()) == ['{"a":1}', '{"a":2}', "", '{"a":3}']  # blank lines pass through, ingest ignores them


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


def mk(tid, ts, text="hello", customer="C9", speaker="customer"):
    return RawTurn(turn_id=tid, conversation_id="V9", customer_id=customer, event_ts=datetime.fromisoformat(ts),
                   landed_ts=datetime(2026, 6, 10), channel="chat", speaker=speaker, text_redacted=text)


def _orderings(turns):
    for perm in itertools.permutations(turns):
        yield list(perm)


def test_equal_event_ts_ties_break_by_turn_id():
    turns = [mk("T2", "2026-06-01 09:00:00", "I lost my job, hardship"), mk("T1", "2026-06-01 09:00:00", "my hardship"),
             mk("T3", "2026-06-01 09:05:00"), mk("T4", "2026-06-01 09:06:00")]
    for order in _orderings(turns):
        for m in (build_memory(order), incremental(order)):
            assert [r.turn_id for r in m.recent_turns] == ["T2", "T3", "T4"]
            assert m.history_summary.key_facts[0].turn_id == "T1"


def test_fractional_seconds_in_same_second_order_by_real_ts():
    # real order: Z (.2s) before A (.7s); fmt_ts strings and ids would say the opposite
    turns = [mk("A", "2026-06-01 09:00:00.700000", "hardship again"), mk("Z", "2026-06-01 09:00:00.200000", "hardship"),
             mk("T3", "2026-06-01 09:05:00"), mk("T4", "2026-06-01 09:06:00")]
    for order in _orderings(turns):
        for m in (build_memory(order), incremental(order)):
            assert [r.turn_id for r in m.recent_turns] == ["A", "T3", "T4"]
            assert [k.turn_id for k in m.history_summary.key_facts] == ["Z"]


def test_key_fact_latest_uses_real_ts_within_same_second():
    turns = [mk("B", "2026-06-01 09:00:00.100000", "hardship"), mk("A", "2026-06-01 09:00:00.900000", "hardship"),
             mk("T3", "2026-06-02 09:00:00"), mk("T4", "2026-06-02 09:01:00"), mk("T5", "2026-06-02 09:02:00")]
    for order in _orderings(turns):
        for m in (build_memory(order), incremental(order)):
            assert m.history_summary.key_facts[0].turn_id == "A"
            assert m.history_summary.intent_counts == {"hardship": 2}


def test_batch_duplicate_turn_id_keeps_first_occurrence():
    first, second = mk("T1", "2026-06-01 09:00:00", "first"), mk("T1", "2026-06-01 09:00:00", "second")
    assert build_memory([first, second]).recent_turns[0].text_redacted == "first"
    assert build_memory([second, first]).recent_turns[0].text_redacted == "second"


def test_apply_with_seen_and_no_memory_returns_none():
    assert apply_turn(None, mk("T1", "2026-06-01 09:00:00"), seen={"T1"}) is None


def test_replayer_passes_whitespace_only_lines_and_utf8(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_bytes('x\n   \n{"t":"café"}\n'.encode("utf-8"))
    assert list(Replayer(p).lines()) == ["x", "   ", '{"t":"café"}']


def test_apply_turn_on_plain_user_memory_without_private_ts():
    turns = by_customer(load_turns())["C001"]
    plain = UserMemory(**EXPECTED["C001"])
    late = next(t for t in turns if t.turn_id == "T008")
    m = apply_turn(plain, late, seen=set())  # falls back to parsing the rendered timestamps
    assert [r.turn_id for r in m.recent_turns] == ["T003", "T004", "T005"]
    assert m.history_summary.intent_counts["rate"] == 2  # not deduped: already folded, no seen given


def test_exactly_three_turns_have_empty_summary():
    turns = [mk(f"T{n}", f"2026-06-01 09:0{n}:00", "I lost my job") for n in (1, 2, 3)]
    for m in (build_memory(turns), incremental(turns)):
        assert m.history_summary.intent_counts == {} and m.history_summary.key_facts == []
        assert [r.turn_id for r in m.recent_turns] == ["T1", "T2", "T3"]


def test_folded_turn_reapplied_without_seen_double_counts():
    """Documents the known limit: UserMemory cannot tell a folded turn was already counted."""
    turns = by_customer(load_turns())["C001"]
    again = apply_turn(incremental(turns), next(t for t in turns if t.turn_id == "T001"), seen=set())
    assert again.history_summary.intent_counts["change_of_circumstances"] == 2


def test_seen_is_required_keyword_only():
    t = mk("T1", "2026-06-01 09:00:00")
    with pytest.raises(TypeError):
        apply_turn(None, t)
    with pytest.raises(TypeError):
        apply_turn(None, t, set())
