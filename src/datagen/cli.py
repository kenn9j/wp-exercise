"""python -m datagen --seed 42 --out data"""
from __future__ import annotations

import argparse
from pathlib import Path

from datagen.output import write_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="datagen", description="Seeded synthetic turns (history and replay).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    write_dataset(args.seed, args.out)
    print(f"wrote {args.out / 'history.jsonl'}, {args.out / 'replay.jsonl'}, {args.out / 'defects.json'}")
    return 0
