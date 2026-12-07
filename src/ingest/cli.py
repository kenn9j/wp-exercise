import argparse

import duckdb

from contract.ddl import create_all
from ingest import FileSource, load


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ingest", description="Ingest a JSONL turn file into DuckDB.")
    p.add_argument("--file", required=True)
    p.add_argument("--db", required=True)
    args = p.parse_args(argv)
    con = duckdb.connect(args.db)
    try:
        create_all(con)
        c = load(FileSource(args.file), con)
    finally:
        con.close()
    print(f"landed={c.landed} skipped_duplicates={c.skipped_duplicates} dead_lettered={c.dead_lettered}")
    return 0
