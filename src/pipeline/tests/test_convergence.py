"""Convergence: memory built turn by turn while replaying equals the dbt batch build (decision 0002)."""
import json
import random
import shutil
from pathlib import Path

import duckdb
import pytest

from datagen.cli import main as gen_main
from ingest import FileSource
from memory.compaction import build_all
from memory.replayer import Replayer
from pipeline.run import dbt_build, dbt_memories, diff_memories, ingest_and_compact

import os

if shutil.which("dbt") is None and os.environ.get("CI"):
    raise RuntimeError("dbt must be on PATH in CI; the convergence tests may not be skipped")
needs_dbt = pytest.mark.skipif(shutil.which("dbt") is None, reason="dbt not on PATH (run via uv)")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    out = tmp_path_factory.mktemp("data")
    gen_main(["--seed", "42", "--out", str(out)])
    db = out / "conv.duckdb"
    con = duckdb.connect(str(db))
    result = ingest_and_compact(con, [FileSource(out / "history.jsonl"), Replayer(out / "replay.jsonl")])
    batch_python = build_all(con)
    con.close()
    build = dbt_build(db)
    assert build.returncode == 0, build.stdout[-3000:]
    con = duckdb.connect(str(db), read_only=True)
    yield out, result, batch_python, dbt_memories(con)
    con.close()


@needs_dbt
def test_replay_turn_by_turn_equals_dbt_batch(run):
    _, result, _, dbt = run
    assert len(result.memories) >= 10
    assert diff_memories(result.memories, dbt) == []


@needs_dbt
def test_python_batch_equals_python_incremental(run):
    _, result, batch, _ = run
    assert {c: m.model_dump(mode="json") for c, m in batch.items()} == {
        c: m.model_dump(mode="json") for c, m in result.memories.items()
    }


@needs_dbt
def test_shuffled_arrival_converges(run, tmp_path):
    """Same lines in a different arrival order give the same memory (late and out-of-order turns).

    Exception by contract rule 2: a reused turn_id resolves to whichever copy lands first,
    so the customer owning a reused turn_id is excluded.
    """
    out, _, _, dbt = run
    lines = (out / "history.jsonl").read_text().splitlines() + (out / "replay.jsonl").read_text().splitlines()
    payloads: dict[str, set[str]] = {}
    owner: dict[str, str] = {}
    for line in lines:
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        payloads.setdefault(d.get("turn_id"), set()).add(line.strip())
        if "customer_id" in d:
            owner[d["turn_id"]] = d["customer_id"]
    reused = {owner[t] for t, p in payloads.items() if len(p) > 1 and t in owner}
    random.Random(7).shuffle(lines)
    shuffled = tmp_path / "shuffled.jsonl"
    shuffled.write_text("\n".join(lines) + "\n")
    again = ingest_and_compact(duckdb.connect(str(tmp_path / "s.duckdb")), [FileSource(shuffled)])
    py = {c: m for c, m in again.memories.items() if c not in reused}
    assert len(py) >= 9
    assert diff_memories(py, {c: v for c, v in dbt.items() if c in py}) == []


@needs_dbt
def test_ingest_counts_match_planted_defects(run):
    out, result, _, _ = run
    defects = json.loads((out / "defects.json").read_text())["defects"]
    c = result.counts
    assert c["file:history.jsonl:skipped"] == defects["exact_duplicate_lines"]
    dead = c["file:history.jsonl:dead_lettered"] + c["replay:dead_lettered"]
    malformed = sum(v for k, v in defects.items() if k.startswith("malformed"))
    assert dead == malformed + defects["replay_turn_id_reuse"]
