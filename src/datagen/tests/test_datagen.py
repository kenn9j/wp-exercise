"""The generator is checked against the contract (issue #8). Written before the implementation."""
import json
import re
from collections import Counter

import pytest
from pydantic import ValidationError

from contract.events import Channel, Speaker, TurnEvent
from contract.intent import classify
from datagen import DEFECTS, manifest
from datagen.cli import main

SEED = 42
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
PII = {
    "phone": re.compile(r"\b0400 000 \d{3}\b"),
    "email": re.compile(r"\b[\w.]+@example\.com\b"),
    "address": re.compile(r"\b\d+ Example Street\b"),
    "account": re.compile(r"\bBSB 000-000 account 00000000\b"),
}
INTENTS = {"hardship", "change_of_circumstances", "complaint", "repayment", "rate",
           "refinance", "balance", "other"}
MALFORMED_REASON = {"customer_id": "malformed_missing_customer_id",
                    "event_ts": "malformed_bad_timestamp",
                    "speaker": "malformed_unknown_speaker"}


def _run(seed: int, out) -> None:
    assert main(["--seed", str(seed), "--out", str(out)]) == 0


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    out = tmp_path_factory.mktemp("data42")
    _run(SEED, out)
    history = (out / "history.jsonl").read_text(encoding="utf-8").splitlines()
    replay = (out / "replay.jsonl").read_text(encoding="utf-8").splitlines()
    return history, replay


def _split(lines):
    """Return (valid TurnEvents in file order, [(line, ValidationError)] for malformed lines)."""
    valid, bad = [], []
    for line in lines:
        try:
            valid.append(TurnEvent.model_validate_json(line))
        except ValidationError as err:
            bad.append((line, err))
    return valid, bad


def test_same_seed_gives_identical_bytes(tmp_path):
    _run(SEED, tmp_path / "a")
    _run(SEED, tmp_path / "b")
    for name in ("history.jsonl", "replay.jsonl", "defects.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_different_seed_differs(tmp_path, generated):
    _run(7, tmp_path / "other")
    assert (tmp_path / "other" / "history.jsonl").read_bytes() != \
        ("\n".join(generated[0]) + "\n").encode("utf-8")


def test_every_valid_line_parses_as_turn_event(generated):
    history, replay = generated
    valid, bad = _split(history + replay)
    assert len(valid) + len(bad) == len(history) + len(replay)
    for event in valid:
        assert event.schema_version == 1
        assert event.channel in set(Channel)
        assert event.speaker in set(Speaker)


def test_timestamps_are_iso_utc_with_z(generated):
    history, replay = generated
    valid, _ = _split(history + replay)
    assert valid
    for event in valid:
        assert event.event_ts.utcoffset().total_seconds() == 0
    for line in history + replay:
        raw = json.loads(line)
        if "event_ts" in raw and isinstance(raw["event_ts"], str) and TS_RE.match(raw["event_ts"]) is None:
            assert raw["event_ts"] == "2026-02-30T09:00:00Z"  # the planted bad timestamp only


def test_malformed_count_is_three_with_named_reasons(generated):
    history, replay = generated
    _, bad = _split(history + replay)
    assert len(bad) == 3
    reasons = Counter(MALFORMED_REASON[err.errors()[0]["loc"][0]] for _, err in bad)
    assert reasons == {k: v for k, v in DEFECTS.items() if k.startswith("malformed_")}
    assert reasons == Counter({"malformed_missing_customer_id": 1,
                               "malformed_bad_timestamp": 1,
                               "malformed_unknown_speaker": 1})


def test_exact_duplicate_count_is_two(generated):
    history, _ = generated
    assert len(history) - len(set(history)) == 2
    assert DEFECTS["exact_duplicate_lines"] == 2


def test_replay_turn_id_reuse_is_one(generated):
    history, replay = generated
    hist_valid, _ = _split(history)
    hist_by_id = {t.turn_id: t for t in hist_valid}
    replay_valid, _ = _split(replay)
    reused = [t for t in replay_valid if t.turn_id in hist_by_id and t != hist_by_id[t.turn_id]]
    assert len(reused) == 1
    assert reused[0].text != hist_by_id[reused[0].turn_id].text
    assert reused[0].speaker == "agent"  # reuses an agent turn id, so speaker alternation holds
    assert DEFECTS["replay_turn_id_reuse"] == 1


def test_late_arriving_turn_is_one(generated):
    history, replay = generated
    hist_valid, _ = _split(history)
    last_hist = {}
    for t in hist_valid:
        last_hist[t.customer_id] = max(last_hist.get(t.customer_id, t.event_ts), t.event_ts)
    replay_valid, _ = _split(replay)
    late = [t for t in replay_valid if t.customer_id in last_hist and t.event_ts < last_hist[t.customer_id]]
    assert len(late) == 1
    assert DEFECTS["late_arriving_turn"] == 1


def test_out_of_order_is_three_swapped_adjacent_pairs(generated):
    history, _ = generated
    valid, _ = _split(history)
    running, out_of_order = None, 0
    for t in valid:
        if running is not None and t.event_ts < running:
            out_of_order += 1
        running = t.event_ts if running is None else max(running, t.event_ts)
    assert out_of_order == 3
    assert DEFECTS["out_of_order_swapped_pairs"] == 3


def test_each_pii_kind_appears(generated):
    history, replay = generated
    texts = [t.text for t in _split(history + replay)[0]]
    for kind, pattern in PII.items():
        assert any(pattern.search(text) for text in texts), kind


def test_replay_has_pii_hit_on_a_replay_customer(generated):
    _, replay = generated
    replay_valid, _ = _split(replay)
    hits = [t for t in replay_valid if t.speaker == "customer"
            and any(p.search(t.text) for p in PII.values())]
    assert hits, "no PII in replay customer turns"
    assert any(t.customer_id == "C010" for t in hits)


def test_quiet_customer_newest_turn_is_customer_after_long_gap(generated):
    history, _ = generated
    hist_valid, _ = _split(history)
    by_customer = {}
    for t in hist_valid:
        by_customer.setdefault(t.customer_id, []).append(t)
    quiet = []
    for customer, turns in by_customer.items():
        ordered = sorted(turns, key=lambda t: t.event_ts)
        if len(ordered) > 1 and (ordered[-1].event_ts - ordered[-2].event_ts).days > 90:
            quiet.append((customer, ordered[-1]))
    assert len(quiet) == 1
    customer, newest = quiet[0]
    assert newest.speaker == "customer"


def test_replay_change_of_circumstances_for_history_customer(generated):
    history, replay = generated
    hist_customers = {t.customer_id for t in _split(history)[0]}
    replay_valid, _ = _split(replay)
    hits = [t for t in replay_valid if t.customer_id in hist_customers
            and t.speaker == "customer" and classify(t.text) == "change_of_circumstances"]
    assert hits


def test_replay_c001_continues_v001_on_history_channel(generated):
    history, replay = generated
    hist_valid, _ = _split(history)
    v001_channels = {t.channel for t in hist_valid if t.conversation_id == "V001"}
    assert len(v001_channels) == 1
    replay_valid, _ = _split(replay)
    c001 = [t for t in replay_valid if t.customer_id == "C001"]
    assert c001
    assert {t.conversation_id for t in c001} == {"V001"}
    assert {t.channel for t in c001} == v001_channels


def test_storylines_exist(generated):
    history, replay = generated
    hist_valid, _ = _split(history)
    replay_valid, _ = _split(replay)
    hist_customers = {t.customer_id for t in hist_valid}
    replay_customers = {t.customer_id for t in replay_valid}
    assert replay_customers - hist_customers, "no replay-only customer"
    assert hist_customers - replay_customers, "no history-only customer"
    assert 2 <= len({t.conversation_id for t in replay_valid}) <= 3
    assert 20 <= len(replay) <= 30
    channels_by_conv = {}
    for t in hist_valid:
        channels_by_conv.setdefault(t.conversation_id, set()).add(t.channel)
    assert any(len(c) > 1 for c in channels_by_conv.values()), "no mid-topic channel switch"


def test_volumes_match_plan(generated):
    history, replay = generated
    hist_valid, _ = _split(history)
    replay_valid, _ = _split(replay)
    assert len({t.turn_id for t in hist_valid}) == 300
    assert len({t.conversation_id for t in hist_valid}) == 30
    assert len({t.customer_id for t in hist_valid + replay_valid}) == 10


def test_intents_vary(generated):
    history, replay = generated
    valid, _ = _split(history + replay)
    assert {classify(t.text) for t in valid} >= INTENTS


def test_defects_json_matches_manifest(tmp_path):
    _run(SEED, tmp_path)
    written = json.loads((tmp_path / "defects.json").read_text(encoding="utf-8"))
    assert written == manifest(SEED)
    assert manifest(SEED)["defects"] == DEFECTS
    assert DEFECTS == {
        "malformed_missing_customer_id": 1,
        "malformed_bad_timestamp": 1,
        "malformed_unknown_speaker": 1,
        "exact_duplicate_lines": 2,
        "out_of_order_swapped_pairs": 3,
        "late_arriving_turn": 1,
        "replay_turn_id_reuse": 1,
    }
