from pathlib import Path

import duckdb

DDL = (Path(__file__).parent / "ddl.sql").read_text()


def create_all(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(DDL)
