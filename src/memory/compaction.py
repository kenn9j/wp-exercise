"""Compaction as pure functions on contract types (README rules 4-7). No I/O except `build_all` (read-only)."""
from collections.abc import Collection, Iterable
from datetime import datetime

from pydantic import PrivateAttr

from contract import HistorySummary, KeyFact, RawTurn, RecentTurn, UserMemory, fmt_ts
from contract.intent import classify
from contract.memory import FACT_INTENTS, RECENT_WINDOW
from contract.timefmt import TS_FORMAT

# (event_ts, turn_id, rendered turn): rule 4 order is the real datetime, then turn_id.
_Item = tuple[datetime, str, RecentTurn]


class _Memory(UserMemory):
    """UserMemory that also remembers full-precision event_ts of the turns it shows.

    The contract renders timestamps to whole seconds, so two turns in the same second would be
    ambiguous when re-read from strings. The private map is not part of the model dump.
    """
    _ts: dict[str, datetime] = PrivateAttr(default_factory=dict)


def _parse(s: str) -> datetime:
    return datetime.strptime(s, TS_FORMAT)


def _item(t: RawTurn) -> _Item:
    ts = t.event_ts.replace(tzinfo=None) if t.event_ts.tzinfo is None else t.event_ts
    r = RecentTurn(turn_id=t.turn_id, event_ts=fmt_ts(t.event_ts), channel=t.channel,
                   speaker=t.speaker, text_redacted=t.text_redacted)
    return (ts, t.turn_id, r)


def _known_ts(memory: UserMemory, turn_id: str, rendered: str) -> datetime:
    return getattr(memory, "_ts", {}).get(turn_id) or _parse(rendered)


def _fold(counts: dict[str, int], facts: dict[str, tuple[datetime, str, KeyFact]], item: _Item) -> None:
    """Add an older turn to the summary state (mutates the local copies only)."""
    ts, tid, t = item
    intent = classify(t.text_redacted)
    counts[intent] = counts.get(intent, 0) + 1
    if t.speaker == "customer" and intent in FACT_INTENTS:
        cur = facts.get(intent)
        if cur is None or (ts, tid) > (cur[0], cur[1]):
            facts[intent] = (ts, tid, KeyFact(intent=intent, turn_id=tid, event_ts=t.event_ts,
                                              text_redacted=t.text_redacted))


def _assemble(customer_id: str, items: list[_Item], counts: dict[str, int],
              facts: dict[str, tuple[datetime, str, KeyFact]]) -> UserMemory:
    """`items` sorted ascending; the last RECENT_WINDOW stay verbatim, the rest are folded in."""
    cut = max(len(items) - RECENT_WINDOW, 0)
    for it in items[:cut]:
        _fold(counts, facts, it)
    recent = items[cut:]
    m = _Memory(
        customer_id=customer_id, as_of_ts=items[-1][2].event_ts, recent_turns=[r for _, _, r in recent],
        history_summary=HistorySummary(intent_counts=dict(sorted(counts.items())),
                                       key_facts=[facts[i][2] for i in sorted(facts)]),
    )
    m._ts = {tid: ts for ts, tid, _ in recent} | {tid: ts for ts, tid, _ in facts.values()}
    return m


def build_memory(turns: Iterable[RawTurn]) -> UserMemory:
    """Batch: memory for one customer from all of their turns, in any order.

    A repeated turn_id counts once and the first occurrence wins (rule 2).
    """
    rows = list(turns)
    if not rows:
        raise ValueError("no turns")
    cids = {t.customer_id for t in rows}
    if len(cids) > 1:
        raise ValueError(f"turns from several customers: {sorted(cids)}")
    unique: dict[str, _Item] = {}
    for t in rows:
        unique.setdefault(t.turn_id, _item(t))
    return _assemble(rows[0].customer_id, sorted(unique.values(), key=lambda i: (i[0], i[1])), {}, {})


def apply_turn(memory: UserMemory | None, turn: RawTurn, *, seen: Collection[str]) -> UserMemory | None:
    """Incremental: return the memory after one more turn; the input is not mutated.

    Idempotent for a turn still in `recent_turns`. A repeat of a turn already folded into the
    summary cannot be recognised from the memory alone: that relies on upstream dedup
    (README rule 2) or on passing the applied turn_ids as `seen` (required, keyword-only, so the guard is never forgotten;
    pass `set()` only when the caller deduplicates), which are skipped.
    Returns None only when the turn is skipped and there is no memory yet.
    """
    if turn.turn_id in seen:
        return memory
    if memory is None:
        return build_memory([turn])
    if memory.customer_id != turn.customer_id:
        raise ValueError(f"turn {turn.turn_id} is for {turn.customer_id}, memory is {memory.customer_id}")
    if any(r.turn_id == turn.turn_id for r in memory.recent_turns):
        return memory
    items = [(_known_ts(memory, r.turn_id, r.event_ts), r.turn_id, r) for r in memory.recent_turns]
    items.append(_item(turn))
    items.sort(key=lambda i: (i[0], i[1]))
    hs = memory.history_summary
    facts = {k.intent: (_known_ts(memory, k.turn_id, k.event_ts), k.turn_id, k) for k in hs.key_facts}
    return _assemble(memory.customer_id, items, dict(hs.intent_counts), facts)


def build_all(con) -> dict[str, UserMemory]:
    """Read-only: memory for every customer in a DuckDB `raw_turns` table."""
    cols = ("turn_id", "conversation_id", "customer_id", "event_ts", "landed_ts", "channel", "speaker",
            "text_redacted")
    rows = con.execute(f"select {', '.join(cols)} from raw_turns order by customer_id, event_ts, turn_id").fetchall()
    grouped: dict[str, list[RawTurn]] = {}
    for r in rows:
        t = RawTurn(**dict(zip(cols, r)))
        grouped.setdefault(t.customer_id, []).append(t)
    return {c: build_memory(ts) for c, ts in grouped.items()}
