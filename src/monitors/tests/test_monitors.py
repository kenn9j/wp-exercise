"""Data-quality monitors are checked against the contract (issue #24). Written before the implementation.

Note on the demo: the fixture rows in src/contract/fixtures/raw_turns.csv are historical (May and June 2026)
and land on 2026-06-10, so the timeliness monitor breaches with default thresholds by design.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pytest
from prometheus_client import generate_latest

from contract.ddl import create_all
from monitors import MonitorResult, Thresholds, evaluate
from monitors.cli import main
from monitors.metrics import build_registry, scrape

FIXTURE = Path(__file__).resolve().parents[2] / "contract" / "fixtures" / "raw_turns.csv"
LANDED = datetime(2026, 6, 10, 0, 0, 0)
ENV_KEYS = ("WP_MON_LAG_P95_S", "WP_MON_VOLUME_MIN", "WP_MON_VOLUME_MAX", "WP_MON_DEAD_LETTER_MAX")
CSV_TYPES = "{'event_ts': 'TIMESTAMP', 'landed_ts': 'TIMESTAMP'}"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def con():
    """Contract DDL, fixture rows loaded into raw_turns (8 rows)."""
    c = duckdb.connect(":memory:")
    create_all(c)
    c.execute(f"INSERT INTO raw_turns SELECT * FROM read_csv('{FIXTURE}', header=true, types={CSV_TYPES})")
    yield c
    c.close()


def _by_name(results: list[MonitorResult]) -> dict[str, MonitorResult]:
    return {r.name: r for r in results}


def _insert_dead_letters(c: duckdb.DuckDBPyConnection, reasons: list[str]) -> None:
    for i, reason in enumerate(reasons):
        c.execute("INSERT INTO dead_letter VALUES (?, ?, ?)", [f"h{i:03d}", reason, LANDED])


def _raw_row(turn_id: str, event_ts: datetime, landed_ts: datetime = LANDED,
             customer_id: str | None = "C001") -> list:
    return [turn_id, "V001", customer_id, event_ts, landed_ts, "chat", "customer", "text", f"hash-{turn_id}"]


RAW_INSERT = "INSERT INTO raw_turns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"


# Volume: 8 fixture rows against the default band 200..2000.

def test_fixture_volume_below_default_min_breaches(con):
    results = _by_name(evaluate(con))
    assert results["raw_turns_rows"].value == 8
    assert results["volume_below_min"].threshold == 200
    assert results["volume_below_min"].status == "breach"
    assert results["volume_above_max"].threshold == 2000
    assert results["volume_above_max"].status == "ok"


@pytest.mark.parametrize(
    ("env", "status_min", "status_max"),
    [
        ({"WP_MON_VOLUME_MIN": "8", "WP_MON_VOLUME_MAX": "8"}, "ok", "ok"),  # both edges inclusive
        ({"WP_MON_VOLUME_MIN": "9", "WP_MON_VOLUME_MAX": "8"}, "breach", "ok"),
        ({"WP_MON_VOLUME_MIN": "1", "WP_MON_VOLUME_MAX": "7"}, "ok", "breach"),
    ],
)
def test_volume_band_edges(con, monkeypatch, env, status_min, status_max):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    results = _by_name(evaluate(con))
    assert results["volume_below_min"].status == status_min
    assert results["volume_above_max"].status == status_max


# Validity: dead letters, default threshold 10.

def test_dead_letter_total_edge_at_threshold(con):
    reasons = ["invalid_json"] * 4 + ["schema_invalid"] * 3 + ["turn_id_conflict"] * 3
    _insert_dead_letters(con, reasons)
    results = _by_name(evaluate(con))
    assert results["dead_letter_total"].value == 10
    assert results["dead_letter_total"].threshold == 10
    assert results["dead_letter_total"].status == "ok"
    assert results["dead_letter_invalid_json"].value == 4
    assert results["dead_letter_schema_invalid"].value == 3
    assert results["dead_letter_turn_id_conflict"].value == 3


def test_dead_letter_one_over_threshold_breaches(con):
    _insert_dead_letters(con, ["invalid_json"] * 11)
    results = _by_name(evaluate(con))
    assert results["dead_letter_total"].status == "breach"
    assert results["dead_letter_turn_id_conflict"].value == 0


# Timeliness: lag = landed_ts - event_ts in seconds.

def test_timeliness_quantiles_on_known_lags(con):
    con.execute("DELETE FROM raw_turns")
    for i, lag in enumerate(range(10, 101, 10)):  # lags 10, 20, ..., 100 seconds
        con.execute(RAW_INSERT, _raw_row(f"L{i:03d}", LANDED - timedelta(seconds=lag)))
    results = _by_name(evaluate(con))
    assert results["timeliness_p50_s"].value == pytest.approx(55.0)
    assert results["timeliness_p95_s"].value == pytest.approx(95.5)
    assert results["timeliness_max_s"].value == pytest.approx(100.0)
    assert results["timeliness_p95_s"].threshold == 3600
    assert results["timeliness_p95_s"].status == "ok"


def test_timeliness_p95_breaches_when_threshold_lowered(con, monkeypatch):
    con.execute("DELETE FROM raw_turns")
    for i, lag in enumerate(range(10, 101, 10)):
        con.execute(RAW_INSERT, _raw_row(f"L{i:03d}", LANDED - timedelta(seconds=lag)))
    monkeypatch.setenv("WP_MON_LAG_P95_S", "90")
    assert _by_name(evaluate(con))["timeliness_p95_s"].status == "breach"


def test_fixture_timeliness_breaches_by_design(con):
    # Historical fixture rows land days after event_ts, so p95 far exceeds 3600 s.
    results = _by_name(evaluate(con))
    assert results["timeliness_p95_s"].value > 3600
    assert results["timeliness_p95_s"].status == "breach"


# Uniqueness and completeness.

def test_clean_fixture_passes_uniqueness_and_completeness(con):
    results = _by_name(evaluate(con))
    assert results["uniqueness_raw_turns_dupes"].value == 0
    assert results["uniqueness_raw_turns_dupes"].status == "ok"
    assert results["completeness_null_required"].value == 0
    assert results["completeness_null_required"].status == "ok"
    assert "uniqueness_fct_turn_dupes" not in results  # fct_turn is built by dbt, not present here


def _loose_db() -> duckdb.DuckDBPyConnection:
    """raw_turns without PRIMARY KEY or NOT NULL, as a dbt-built or hand-loaded table could be."""
    c = duckdb.connect(":memory:")
    c.execute(f"CREATE TABLE raw_turns AS SELECT * FROM read_csv('{FIXTURE}', header=true, types={CSV_TYPES})")
    c.execute("CREATE TABLE dead_letter (payload_hash VARCHAR, reason VARCHAR, rejected_ts TIMESTAMP)")
    return c


def test_duplicate_and_null_flip_uniqueness_and_completeness_to_breach():
    c = _loose_db()
    c.execute(RAW_INSERT, _raw_row("T001", LANDED - timedelta(seconds=60)))  # duplicate turn_id T001
    c.execute(RAW_INSERT, _raw_row("T999", LANDED, customer_id=None))  # null customer_id
    c.execute("CREATE TABLE fct_turn (turn_id VARCHAR, conversation_id VARCHAR, customer_id VARCHAR, "
              "speaker VARCHAR, intent VARCHAR, event_ts TIMESTAMP)")
    c.execute("INSERT INTO fct_turn VALUES ('T001', 'V001', 'C001', 'customer', 'hardship', ?)", [LANDED])
    c.execute("INSERT INTO fct_turn VALUES ('T001', 'V001', 'C001', 'customer', 'hardship', ?)", [LANDED])

    results = _by_name(evaluate(c))
    assert results["uniqueness_raw_turns_dupes"].value == 1
    assert results["uniqueness_raw_turns_dupes"].status == "breach"
    assert results["uniqueness_fct_turn_dupes"].value == 1
    assert results["uniqueness_fct_turn_dupes"].status == "breach"
    assert results["completeness_null_required"].value == 1
    assert results["completeness_null_required"].status == "breach"
    c.close()


# Thresholds from the environment.

def test_thresholds_from_env_override_defaults(monkeypatch):
    assert Thresholds.from_env() == Thresholds(lag_p95_s=3600.0, volume_min=200, volume_max=2000,
                                               dead_letter_max=10)
    monkeypatch.setenv("WP_MON_LAG_P95_S", "120.5")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "5")
    monkeypatch.setenv("WP_MON_VOLUME_MAX", "50")
    monkeypatch.setenv("WP_MON_DEAD_LETTER_MAX", "2")
    assert Thresholds.from_env() == Thresholds(lag_p95_s=120.5, volume_min=5, volume_max=50, dead_letter_max=2)


def test_thresholds_reject_non_numeric_env(monkeypatch):
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "lots")
    with pytest.raises(ValueError):
        Thresholds.from_env()


def test_evaluate_uses_env_thresholds(con, monkeypatch):
    monkeypatch.setenv("WP_MON_LAG_P95_S", "1e9")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "1")
    monkeypatch.setenv("WP_MON_VOLUME_MAX", "100")
    results = evaluate(con)
    assert all(r.status == "ok" for r in results)


# Metrics text.

def test_metrics_text_contains_expected_series(con):
    _insert_dead_letters(con, ["invalid_json"] * 3 + ["schema_invalid"])
    text = generate_latest(build_registry(con)).decode()
    assert "wp_raw_turns_total 8.0" in text
    assert 'wp_lag_seconds{quantile="0.5"}' in text
    assert 'wp_lag_seconds{quantile="0.95"}' in text
    assert 'wp_lag_seconds{quantile="max"}' in text
    assert 'wp_dead_letter_total{reason="invalid_json"} 3.0' in text
    assert 'wp_dead_letter_total{reason="schema_invalid"} 1.0' in text
    assert 'wp_monitor_value{monitor="uniqueness_raw_turns_dupes"} 0.0' in text
    assert 'wp_monitor_breach{monitor="volume_below_min"} 1.0' in text
    assert 'wp_monitor_breach{monitor="volume_above_max"} 0.0' in text


def test_scrape_returns_metrics_for_file_db(tmp_path):
    db = tmp_path / "wh.duckdb"
    c = duckdb.connect(str(db))
    create_all(c)
    c.execute(f"INSERT INTO raw_turns SELECT * FROM read_csv('{FIXTURE}', header=true, types={CSV_TYPES})")
    c.close()
    body = scrape(str(db))
    assert b"wp_raw_turns_total 8.0" in body


# CLI.

def _file_db(tmp_path, with_fixture=True) -> str:
    db = tmp_path / "wh.duckdb"
    c = duckdb.connect(str(db))
    create_all(c)
    if with_fixture:
        c.execute(f"INSERT INTO raw_turns SELECT * FROM read_csv('{FIXTURE}', header=true, types={CSV_TYPES})")
    c.close()
    return str(db)


def test_cli_once_prints_json_report(tmp_path, capsys):
    db = _file_db(tmp_path)
    assert main(["--db", db, "--once"]) == 0  # breach without --fail-on-breach still exits 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "breach"
    assert "volume_below_min" in report["breaches"]
    assert "timeliness_p95_s" in report["breaches"]
    names = {r["name"] for r in report["results"]}
    assert {"raw_turns_rows", "dead_letter_total", "completeness_null_required"} <= names
    row = next(r for r in report["results"] if r["name"] == "raw_turns_rows")
    assert row["value"] == 8


def test_cli_fail_on_breach_exit_code(tmp_path, monkeypatch, capsys):
    db = _file_db(tmp_path)
    assert main(["--db", db, "--once", "--fail-on-breach"]) == 1
    capsys.readouterr()
    monkeypatch.setenv("WP_MON_LAG_P95_S", "1e9")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "1")
    assert main(["--db", db, "--once", "--fail-on-breach"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ok"
    assert report["breaches"] == []
