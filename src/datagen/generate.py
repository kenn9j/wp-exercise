"""Seeded synthetic history and replay (issue #8).

A pure function of the seed: random.Random(seed), a fixed base date, no wall-clock time, no set iteration.
Texts carry raw fake PII on purpose; ingest redacts it (contract README rule 3).
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from datagen.plan import DEFECTS, PII_KINDS

BASE_DATE = datetime(2026, 1, 1, tzinfo=UTC)
HISTORY_END = datetime(2026, 7, 1, tzinfo=UTC)
RECENT_TURN = datetime(2026, 6, 28, 10, 0, tzinfo=UTC)
FIELD_ORDER = ("turn_id", "conversation_id", "customer_id", "event_ts", "channel", "speaker", "text",
               "schema_version")
CHANNELS = ("chat", "phone", "branch")
INTENT_ORDER = ("hardship", "change_of_circumstances", "complaint", "repayment", "rate", "refinance",
                "balance", "other")

# Each intent has customer phrases that carry its contract keyword (intent_rules.csv).
CUSTOMER_TEXT = {
    "hardship": ("I lost my job last month and need hardship support.",
                 "I cannot pay the full amount this month.",
                 "My reduced hours mean money is tight."),
    "change_of_circumstances": ("I changed jobs, so my income has moved.",
                                "I have a new job starting next week.",
                                "We separated in March and the budget changed.",
                                "We are expecting a new baby soon.",
                                "We moved house last month."),
    "complaint": ("I want to make a complaint about the last call.",
                  "I am unhappy with how this was handled.",
                  "I am not happy with the fees."),
    "repayment": ("Can I make an extra payment this month?",
                  "What is my repayment date?",
                  "I want to pay off part of the loan early."),
    "rate": ("What is the interest rate on my loan now?",
             "Can you explain my interest rate?"),
    "refinance": ("Can I refinance this loan with another lender?",
                  "I would like to refinance my home loan."),
    "balance": ("Please check my loan balance.", "What is my current balance?"),
    "other": ("Thanks, that is all I needed.", "Okay, sounds good.",
              "Can you send me a copy of the letter?"),
}
AGENT_TEXT = ("Thanks for calling, I can help with that.",
              "I have noted that on your file.",
              "Let me check that for you now.",
              "Is there anything else I can help with today?")
# Obviously fake PII, appended to some customer texts.
PII_TEXT = {
    "phone": " You can reach me on 0400 000 123.",
    "email": " My email is jo.test@example.com.",
    "address": " I live at 12 Example Street, Testville.",
    "account": " My bank details are BSB 000-000 account 00000000.",
}

# Conversation i (0-based) is V{i+1:03d}. 30 conversations over 9 history customers (C010 is replay-only).
CUSTOMER_OF = (("C001",) * 4 + ("C002",) * 4 + ("C003",) * 3 + ("C004",) * 4 + ("C005",) * 2
               + ("C006",) * 3 + ("C007",) * 3 + ("C008",) * 3 + ("C009",) * 4)
TURNS_PER_CONV = 10
QUIET_START_CONV = 15  # V016, C005: first of the two quiet conversations
SWITCH_CONV = 11       # V012: chat for 5 turns, then phone, same topic
QUIET_CONV = 16        # V017, C005: long quiet gap, then one recent turn

LATE_TEXT = "I changed jobs last week and forgot to mention it."
REUSED_TEXT = "Thanks for waiting, I have updated the file for you."  # an agent line for an agent slot
STORY_C001 = (  # replay storyline 1: late change of circumstances, continues V001
    "Following up on my case, I have a new job now.",
    "Thanks for letting me know, I will update your file.",
    "Since then we separated and my budget changed.",
    "Let me check that for you now.",
    "Can you check my loan balance again?",
    "I have noted that on your file.",
    "Thanks, that is all I needed.",
    "Is there anything else I can help with today?",
    "Okay, sounds good.",
)
STORY_C002 = (  # replay storyline 2: continues C002's history conversation; index 3 reuses a history turn_id
    "I want to make a complaint about my last statement.",
    "Thanks for calling, I can help with that.",
    "I am unhappy with the rate on my loan.",
    None,
    "Can I make an extra payment this month?",
    "Let me check that for you now.",
    "What is the interest rate on my loan now?",
    "Is there anything else I can help with today?",
)
STORY_C010 = (  # replay storyline 3: replay-only customer, new conversation V031
    "Hello, I am a new customer and want to refinance my loan. You can reach me on 0400 000 123.",
    "Thanks for calling, I can help with that.",
    "Can you explain the refinance options?",
    "Let me check that for you now.",
    "What is my current balance?",
    "I have noted that on your file.",
    "Thanks, that helps.",
)


@dataclass(frozen=True)
class Dataset:
    history: tuple[str, ...]
    replay: tuple[str, ...]


def _fmt(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def _line(rec: dict[str, Any]) -> str:
    out: dict[str, Any] = {}
    for key in FIELD_ORDER:
        if key in rec:
            value = rec[key]
            out[key] = _fmt(value) if isinstance(value, datetime) else value
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))


def _record(conv: str, customer: str, ts: datetime, channel: str, speaker: str, text: str) -> dict[str, Any]:
    return {"conversation_id": conv, "customer_id": customer, "event_ts": ts, "channel": channel,
            "speaker": speaker, "text": text, "schema_version": 1}


def _history_events(rng: random.Random) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for idx, customer in enumerate(CUSTOMER_OF):
        conv = f"V{idx + 1:03d}"
        topic = INTENT_ORDER[idx % len(INTENT_ORDER)]
        channel = CHANNELS[rng.randrange(len(CHANNELS))]
        if idx == QUIET_START_CONV:
            start = BASE_DATE + timedelta(days=4)
        elif idx == QUIET_CONV:
            start = BASE_DATE + timedelta(days=31)
        else:
            start = BASE_DATE + timedelta(seconds=rng.randrange(0, 170 * 86400))
        ts = start
        for k in range(TURNS_PER_CONV):
            if k:
                ts += timedelta(seconds=rng.randint(60, 1200))
            if idx == QUIET_CONV and k == TURNS_PER_CONV - 1:
                ts = RECENT_TURN
            is_quiet_recent = idx == QUIET_CONV and k == TURNS_PER_CONV - 1
            speaker = "customer" if k % 2 == 0 or is_quiet_recent else "agent"
            if idx == SWITCH_CONV:
                channel_now = "chat" if k < 5 else "phone"
            else:
                channel_now = channel
            pool = CUSTOMER_TEXT[topic] if speaker == "customer" else AGENT_TEXT
            events.append(_record(conv, customer, ts, channel_now, speaker, rng.choice(pool)))

    customer_turns = 0
    for ev in events:
        if ev["speaker"] == "customer":
            if customer_turns % 7 == 3:
                kind = PII_KINDS[(customer_turns // 7) % len(PII_KINDS)]
                ev["text"] += PII_TEXT[kind]
            customer_turns += 1

    used: set[datetime] = set()
    for ev in events:
        while ev["event_ts"] in used:
            ev["event_ts"] += timedelta(seconds=1)
        used.add(ev["event_ts"])
    events.sort(key=lambda e: e["event_ts"])
    for n, ev in enumerate(events, start=1):
        ev["turn_id"] = f"H{n:04d}"
    return events


def _malformed_lines() -> list[str]:
    base = {"turn_id": "M001", "conversation_id": "V002", "customer_id": "C001",
            "event_ts": BASE_DATE + timedelta(days=40), "channel": "chat", "speaker": "customer",
            "text": "Okay, sounds good.", "schema_version": 1}
    missing_customer = {k: v for k, v in base.items() if k != "customer_id"}
    bad_timestamp = {**base, "turn_id": "M002", "conversation_id": "V005", "customer_id": "C002",
                     "event_ts": "2026-02-30T09:00:00Z"}
    unknown_speaker = {**base, "turn_id": "M003", "speaker": "bot"}
    return [_line(missing_customer), _line(bad_timestamp), _line(unknown_speaker)]


def _history_lines(rng: random.Random, events: list[dict[str, Any]]) -> list[str]:
    lines = [_line(e) for e in events]
    swaps = sorted(rng.sample(range(20, 280, 5), DEFECTS["out_of_order_swapped_pairs"]))
    for i in swaps:
        lines[i], lines[i + 1] = lines[i + 1], lines[i]
    touched = {j for i in swaps for j in (i, i + 1)}
    sources = [k for k in range(len(lines)) if k not in touched]
    dup_at = sorted(rng.sample(sources, DEFECTS["exact_duplicate_lines"]), reverse=True)
    for k in dup_at:
        lines.insert(k + 1, lines[k])
    for pos, bad in zip((60, 150, 240), _malformed_lines()):
        lines.insert(pos, bad)
    return lines


def _rows(conv: str, customer: str, channel: str, texts: tuple[str | None, ...]) -> list[dict[str, Any]]:
    return [{"conversation_id": conv, "customer_id": customer, "channel": channel,
             "speaker": "customer" if i % 2 == 0 else "agent", "text": text, "schema_version": 1}
            for i, text in enumerate(texts)]


def _storyline(rng: random.Random, start: datetime, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    ts = start
    for n, row in enumerate(rows):
        if n:
            ts += timedelta(seconds=rng.randint(300, 3600))
        out.append({**row, "event_ts": ts})
    return out


def _replay_records(rng: random.Random, history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    last_c001 = max(e["event_ts"] for e in history if e["customer_id"] == "C001")
    v001_channel = next(e["channel"] for e in history if e["conversation_id"] == "V001")
    # S2 continues C002's first conversation; the reused turn_id is one of its agent turns (slot index 3).
    s2_conv = next(e["conversation_id"] for e in history if e["customer_id"] == "C002")
    reuse_src = next(e for e in history if e["conversation_id"] == s2_conv and e["speaker"] == "agent")

    s1 = _storyline(rng, HISTORY_END + timedelta(days=1), _rows("V001", "C001", v001_channel, STORY_C001))
    s2 = _storyline(rng, HISTORY_END + timedelta(days=2),
                    _rows(s2_conv, "C002", reuse_src["channel"], STORY_C002))
    s2[3] = {**reuse_src, "text": REUSED_TEXT, "event_ts": s2[3]["event_ts"]}
    s3 = _storyline(rng, HISTORY_END + timedelta(days=3), _rows("V031", "C010", "branch", STORY_C010))

    replay = sorted(s1 + s2 + s3, key=lambda r: r["event_ts"])
    late = _record("V001", "C001", last_c001 - timedelta(days=3), v001_channel, "customer", LATE_TEXT)
    replay.insert(len(replay) - 3, late)

    n = 0
    for rec in replay:
        if "turn_id" not in rec:
            n += 1
            rec["turn_id"] = f"R{n:04d}"
    return replay


def generate(seed: int) -> Dataset:
    rng = random.Random(seed)
    history = _history_events(rng)
    history_lines = _history_lines(rng, history)
    replay_lines = [_line(r) for r in _replay_records(rng, history)]
    return Dataset(history=tuple(history_lines), replay=tuple(replay_lines))
