"""Compaction as pure functions on contract types (README rules 4-7). No I/O except `build_all` (read-only)."""
from collections.abc import Collection, Iterable

from contract import HistorySummary, KeyFact, RawTurn, RecentTurn, UserMemory, fmt_ts
from contract.intent import classify
from contract.memory import FACT_INTENTS, RECENT_WINDOW


def _recent(t: RawTurn) -> RecentTurn:
    return RecentTurn(turn_id=t.turn_id, event_ts=fmt_ts(t.event_ts), channel=t.channel,
                      speaker=t.speaker, text_redacted=t.text_redacted)


def _key(t: RecentTurn) -> tuple[str, str]:
    return (t.event_ts, t.turn_id)


def _fold(counts: dict[str, int], facts: dict[str, KeyFact], t: RecentTurn) -> None:
    """Add an older turn to the summary state (mutates the local copies only)."""
    intent = classify(t.text_redacted)
    counts[intent] = counts.get(intent, 0) + 1
    if t.speaker == "customer" and intent in FACT_INTENTS:
        cur = facts.get(intent)
        if cur is None or (t.event_ts, t.turn_id) > (cur.event_ts, cur.turn_id):
            facts[intent] = KeyFact(intent=intent, turn_id=t.turn_id, event_ts=t.event_ts,
                                    text_redacted=t.text_redacted)


def _assemble(customer_id: str, recent: list[RecentTurn], older: Iterable[RecentTurn],
              counts: dict[str, int], facts: dict[str, KeyFact], as_of: str) -> UserMemory:
    for t in older:
        _fold(counts, facts, t)
    return UserMemory(
        customer_id=customer_id, as_of_ts=as_of, recent_turns=recent,
        history_summary=HistorySummary(intent_counts=dict(sorted(counts.items())),
                                       key_facts=[facts[i] for i in sorted(facts)]),
    )


def build_memory(turns: Iterable[RawTurn]) -> UserMemory:
    """Batch: memory for one customer from all of their turns, in any order. Duplicate turn_ids count once."""
    rows = list(turns)
    if not rows:
        raise ValueError("no turns")
    cids = {t.customer_id for t in rows}
    if len(cids) > 1:
        raise ValueError(f"turns from several customers: {sorted(cids)}")
    unique = {t.turn_id: _recent(t) for t in rows}
    items = sorted(unique.values(), key=_key)
    cut = max(len(items) - RECENT_WINDOW, 0)
    return _assemble(rows[0].customer_id, items[cut:], items[:cut], {}, {}, items[-1].event_ts)


def apply_turn(memory: UserMemory | None, turn: RawTurn, seen: Collection[str] = ()) -> UserMemory:
    """Incremental: return the memory after one more turn; the input is not mutated.

    Idempotent for a turn still in `recent_turns`. A repeat of a turn already folded into
    the summary cannot be recognised from the memory alone; pass the set of applied
    turn_ids as `seen` to skip those (ingest already dedups upstream, rule 2).
    """
    if turn.turn_id in seen:
        return memory if memory is not None else build_memory([turn])
    if memory is None:
        return build_memory([turn])
    if memory.customer_id != turn.customer_id:
        raise ValueError(f"turn {turn.turn_id} is for {turn.customer_id}, memory is {memory.customer_id}")
    if any(r.turn_id == turn.turn_id for r in memory.recent_turns):
        return memory
    items = sorted([*memory.recent_turns, _recent(turn)], key=_key)
    cut = max(len(items) - RECENT_WINDOW, 0)
    hs = memory.history_summary
    return _assemble(
        memory.customer_id, items[cut:], items[:cut], dict(hs.intent_counts),
        {k.intent: k for k in hs.key_facts}, max(memory.as_of_ts, items[-1].event_ts),
    )


def build_all(con) -> dict[str, UserMemory]:
    """Read-only: memory for every customer in a DuckDB `raw_turns` table."""
    cols = ("turn_id, conversation_id, customer_id, event_ts, landed_ts, channel, speaker, text_redacted")
    rows = con.execute(f"select {cols} from raw_turns order by customer_id, event_ts, turn_id").fetchall()
    grouped: dict[str, list[RawTurn]] = {}
    for r in rows:
        t = RawTurn(**dict(zip(cols.replace(" ", "").split(","), r)))
        grouped.setdefault(t.customer_id, []).append(t)
    return {c: build_memory(ts) for c, ts in grouped.items()}
