"""Validation + idempotent sink into DuckDB raw_turns / dead_letter (contract rules 1-3)."""
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import duckdb
from pydantic import ValidationError

from contract.events import TurnEvent
from contract.source import Source
from ingest.redact import redact

Result = Literal["landed", "skipped", "dead_lettered", "ignored"]


@dataclass(frozen=True)
class LoadCounts:
    landed: int = 0
    skipped_duplicates: int = 0
    dead_lettered: int = 0


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _dead_letter(con: duckdb.DuckDBPyConnection, payload_hash: str, reason: str) -> Result:
    con.execute(
        "INSERT INTO dead_letter VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
        [payload_hash, reason, _now()],
    )
    return "dead_lettered"


def ingest_line(line: str, con: duckdb.DuckDBPyConnection) -> Result:
    """Validate, redact and land one raw line. Safe to call per line (replayer) or per file."""
    stripped = line.strip()
    if not stripped:
        return "ignored"
    # FileSource decodes with surrogateescape, so undecodable bytes round-trip to the raw bytes.
    raw_bytes = stripped.encode("utf-8", errors="surrogateescape")
    payload_hash = hashlib.sha256(raw_bytes).hexdigest()
    try:
        raw_bytes.decode("utf-8")
        raw = json.loads(stripped)
    except (ValueError, RecursionError):  # bad UTF-8, bad JSON, int too large
        return _dead_letter(con, payload_hash, "invalid_json")
    try:
        ev = TurnEvent.model_validate(raw)
    except ValidationError:
        return _dead_letter(con, payload_hash, "schema_invalid")

    existing = con.execute(
        "SELECT payload_hash FROM raw_turns WHERE turn_id = ?", [ev.turn_id]
    ).fetchone()
    if existing:
        if existing[0] == payload_hash:
            return "skipped"
        return _dead_letter(con, payload_hash, "turn_id_conflict")

    con.execute(
        "INSERT INTO raw_turns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ev.turn_id, ev.conversation_id, ev.customer_id,
            ev.event_ts.replace(tzinfo=None), _now(),
            ev.channel.value, ev.speaker.value, redact(ev.text), payload_hash,
        ],
    )
    return "landed"


def load(source: Source, con: duckdb.DuckDBPyConnection) -> LoadCounts:
    landed = skipped = dead = 0
    for line in source.lines():
        match ingest_line(line, con):
            case "landed":
                landed += 1
            case "skipped":
                skipped += 1
            case "dead_lettered":
                dead += 1
            case "ignored":
                pass
    return LoadCounts(landed, skipped, dead)
