"""Contract rule 9, negative case: the dbt test must flag a conversation with two customers."""
from pathlib import Path

import duckdb

SQL = (Path(__file__).resolve().parents[3] / "dbt" / "tests" / "assert_conversation_has_one_customer.sql").read_text()


def _run(rows):
    con = duckdb.connect()
    con.execute("create table fct_turn (turn_id varchar, conversation_id varchar, customer_id varchar)")
    con.executemany("insert into fct_turn values (?, ?, ?)", rows)
    return con.execute(SQL.replace("{{ ref('fct_turn') }}", "fct_turn")).fetchall()


def test_two_customers_in_one_conversation_is_flagged():
    assert _run([("T1", "V1", "C1"), ("T2", "V1", "C2")]) == [("V1", 2)]


def test_one_customer_per_conversation_passes():
    assert _run([("T1", "V1", "C1"), ("T2", "V1", "C1"), ("T3", "V2", "C2")]) == []
