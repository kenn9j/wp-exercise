"""Write history.jsonl, replay.jsonl and defects.json (the manifest) into the output directory."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from datagen.generate import BASE_DATE, Dataset, generate
from datagen.plan import DEFECTS, PII_KINDS


def _manifest(seed: int, data: Dataset) -> dict[str, Any]:
    return {
        "seed": seed,
        "base_date": BASE_DATE.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "schema_version": 1,
        "lines": {"history.jsonl": len(data.history), "replay.jsonl": len(data.replay)},
        "defects": dict(DEFECTS),
        "pii_kinds": list(PII_KINDS),
    }


def manifest(seed: int) -> dict[str, Any]:
    return _manifest(seed, generate(seed))


def _write(path: Path, lines: tuple[str, ...]) -> None:
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def write_dataset(seed: int, out: Path) -> dict[str, Any]:
    data = generate(seed)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "history.jsonl", data.history)
    _write(out / "replay.jsonl", data.replay)
    man = _manifest(seed, data)
    (out / "defects.json").write_text(json.dumps(man, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return man
