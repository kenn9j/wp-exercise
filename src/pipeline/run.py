"""End-to-end run used by `just demo` and the convergence test.

1. Batch: every history line goes through ingest (validate, redact, dedupe, land).
2. Live: the replayer feeds replay lines one at a time through the same `ingest_line`;
   after each landed turn the customer's memory is updated incrementally (compaction).
3. dbt builds fct_turn, fct_conversation and user_memory from the same raw_turns.
"""
import json
import os
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from contract import RawTurn, UserMemory, fmt_ts
from contract.ddl import create_all
from ingest import FileSource
from ingest.sink import ingest_line
from memory.compaction import apply_turn
from memory.replayer import Replayer

ROOT = Path(__file__).resolve().parents[2]
COLS = ("turn_id", "conversation_id", "customer_id", "event_ts", "landed_ts", "channel", "speaker", "text_redacted")


@dataclass
class RunResult:
    counts: Counter = field(default_factory=Counter)
    memories: dict[str, UserMemory] = field(default_factory=dict)


def _landed_turn(con: duckdb.DuckDBPyConnection, line: str) -> RawTurn:
    turn_id = json.loads(line)["turn_id"]
    row = con.execute(f"select {', '.join(COLS)} from raw_turns where turn_id = ?", [turn_id]).fetchone()
    return RawTurn(**dict(zip(COLS, row)))


def ingest_and_compact(con: duckdb.DuckDBPyConnection, sources) -> RunResult:
    """Feed every source line by line through ingest; compact each landed turn as it lands."""
    create_all(con)
    result = RunResult()
    seen: dict[str, set[str]] = {}
    for source in sources:
        for line in source.lines():
            outcome = ingest_line(line, con)
            result.counts[f"{source.name}:{outcome}"] += 1
            if outcome != "landed":
                continue
            turn = _landed_turn(con, line)
            s = seen.setdefault(turn.customer_id, set())
            result.memories[turn.customer_id] = apply_turn(result.memories.get(turn.customer_id), turn, seen=s)
            s.add(turn.turn_id)
    return result


def dbt_build(db_path: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "WP_DB": str(Path(db_path).resolve())}
    return subprocess.run(
        ["dbt", "build", "--profiles-dir", ".", "--vars", "{raw_turns_source: real}"],
        cwd=ROOT / "dbt", env=env, capture_output=True, text=True,
    )


def dbt_memories(con: duckdb.DuckDBPyConnection) -> dict[str, dict]:
    rows = con.execute(
        "select customer_id, as_of_ts, recent_turns::varchar, history_summary::varchar from user_memory"
    ).fetchall()
    return {
        c: {"customer_id": c, "as_of_ts": fmt_ts(a), "recent_turns": json.loads(r), "history_summary": json.loads(h)}
        for c, a, r, h in rows
    }


def diff_memories(python: dict[str, UserMemory], dbt: dict[str, dict]) -> list[str]:
    """Return human-readable differences; empty means the two builds converged."""
    out = []
    py = {c: m.model_dump(mode="json") for c, m in python.items()}
    for c in sorted(set(py) | set(dbt)):
        if c not in py or c not in dbt:
            out.append(f"{c}: only in {'python' if c in py else 'dbt'}")
            continue
        for k in ("as_of_ts", "recent_turns", "history_summary"):
            if py[c][k] != dbt[c][k]:
                out.append(f"{c}.{k}: python={py[c][k]!r} dbt={dbt[c][k]!r}")
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="pipeline", description="Batch load, live replay, dbt, convergence check.")
    p.add_argument("--db", default="data/warehouse.duckdb")
    p.add_argument("--history", default="data/history.jsonl")
    p.add_argument("--replay", default="data/replay.jsonl")
    p.add_argument("--delay", type=float, default=0.0, help="seconds between replayed lines")
    p.add_argument("--force", action="store_true", help="allow replacing a DB file outside data/")
    args = p.parse_args(argv)

    db = Path(args.db)
    if db.exists():
        if "data" not in db.resolve().parent.parts and not args.force:
            raise SystemExit(f"refusing to replace {db} (outside data/); pass --force")
        print(f"replacing {db}")
        for f in (db, Path(f"{db}.wal")):
            f.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    result = ingest_and_compact(con, [FileSource(args.history), Replayer(args.replay, delay=args.delay)])
    print("ingest:", dict(sorted(result.counts.items())))
    print("dead_letter:", con.execute("select reason, count(*) from dead_letter group by 1 order by 1").fetchall())
    con.close()

    try:
        build = dbt_build(db)
    except FileNotFoundError:
        print("dbt not found on PATH: run via `uv run` (or `just demo`)")
        return 2
    print(build.stdout.strip().splitlines()[-1] if build.stdout else build.stderr)
    if build.returncode:
        print(build.stdout[-3000:], build.stderr[-2000:])
        return build.returncode

    con = duckdb.connect(str(db), read_only=True)
    diffs = diff_memories(result.memories, dbt_memories(con))
    print(f"convergence: {len(result.memories)} customers, {len(diffs)} differences")
    for d in diffs[:20]:
        print("  ", d)
    sample = con.execute("select customer_id, recent_turns::varchar, history_summary::varchar from user_memory order by customer_id limit 1").fetchone()
    if sample:
        print("sample user_memory:", json.dumps({"customer_id": sample[0], "recent_turns": json.loads(sample[1]), "history_summary": json.loads(sample[2])}, indent=1)[:1500])
    return 1 if diffs else 0
