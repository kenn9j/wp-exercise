"""Data-quality monitors are checked against the contract (issue #24). Written before the implementation.

Demo note: the fixture rows in src/contract/fixtures/raw_turns.csv are historical (May and June 2026) and land on
2026-06-10. On synthetic historical data the timeliness lag measures data age, so the p95 breach and the
volume breach are expected with default thresholds. Tests pin NOW one hour after LANDED so that the window and
freshness checks are deterministic; CLI and serve tests use the real clock.
"""
import json
import math
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import duckdb
import pytest
from prometheus_client import generate_latest

from contract.ddl import create_all
from monitors import MonitorResult, Thresholds, evaluate
from monitors.cli import main, make_server
from monitors.metrics import build_registry, scrape

FIXTURE = Path(__file__).resolve().parents[2] / "contract" / "fixtures" / "raw_turns.csv"
LANDED = datetime(2026, 6, 10, 0, 0, 0)
NOW = LANDED + timedelta(hours=1)
ENV_KEYS = ("WP_MON_LAG_P95_S", "WP_MON_VOLUME_MIN", "WP_MON_VOLUME_MAX", "WP_MON_DEAD_LETTER_MAX",
            "WP_MON_FRESHNESS_S", "WP_MON_VOLUME_WINDOW_H")
CSV_TYPES = "{'event_ts': 'TIMESTAMP', 'landed_ts': 'TIMESTAMP'}"
RAW_INSERT = "INSERT INTO raw_turns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"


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


def _file_db(tmp_path, with_fixture=True) -> str:
    db = tmp_path / "wh.duckdb"
    c = duckdb.connect(str(db))
    create_all(c)
    if with_fixture:
        c.execute(f"INSERT INTO raw_turns SELECT * FROM read_csv('{FIXTURE}', header=true, types={CSV_TYPES})")
    c.close()
    return str(db)


# Volume: rows landed in the window (default 24 h) against the band 200..2000.

def test_fixture_volume_below_default_min_breaches(con):
    results = _by_name(evaluate(con, now=NOW))
    assert results["raw_turns_rows"].value == 8
    assert results["volume_landed_window"].value == 8
    assert results["volume_landed_below_min"].threshold == 200
    assert results["volume_landed_below_min"].status == "breach"
    assert results["volume_landed_above_max"].threshold == 2000
    assert results["volume_landed_above_max"].status == "ok"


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
    results = _by_name(evaluate(con, now=NOW))
    assert results["volume_landed_below_min"].status == status_min
    assert results["volume_landed_above_max"].status == status_max


def test_volume_counts_only_rows_landed_in_window(con):
    # Landed 48 h before NOW: outside the default 24 h window, still part of raw_turns_rows.
    con.execute(RAW_INSERT, _raw_row("OLD1", LANDED - timedelta(hours=47), landed_ts=LANDED - timedelta(hours=48)))
    results = _by_name(evaluate(con, now=NOW))
    assert results["raw_turns_rows"].value == 9
    assert results["volume_landed_window"].value == 8
    assert results["volume_landed_window"].labels == {"window_h": "24"}


def test_volume_window_env_widens_count(con, monkeypatch):
    con.execute(RAW_INSERT, _raw_row("OLD1", LANDED - timedelta(hours=47), landed_ts=LANDED - timedelta(hours=48)))
    monkeypatch.setenv("WP_MON_VOLUME_WINDOW_H", "72")
    assert _by_name(evaluate(con, now=NOW))["volume_landed_window"].value == 9


# Validity: dead letters, default threshold 10.

def test_dead_letter_total_edge_at_threshold(con):
    reasons = ["invalid_json"] * 4 + ["schema_invalid"] * 3 + ["turn_id_conflict"] * 3
    _insert_dead_letters(con, reasons)
    results = _by_name(evaluate(con, now=NOW))
    assert results["dead_letter_total"].value == 10
    assert results["dead_letter_total"].threshold == 10
    assert results["dead_letter_total"].status == "ok"
    assert results["dead_letter_invalid_json"].value == 4
    assert results["dead_letter_schema_invalid"].value == 3
    assert results["dead_letter_turn_id_conflict"].value == 3


def test_dead_letter_one_over_threshold_breaches(con):
    _insert_dead_letters(con, ["invalid_json"] * 11)
    results = _by_name(evaluate(con, now=NOW))
    assert results["dead_letter_total"].status == "breach"
    assert results["dead_letter_turn_id_conflict"].value == 0


# Timeliness: lag = landed_ts - event_ts in seconds (data age on historical data).

def test_timeliness_quantiles_on_known_lags(con):
    con.execute("DELETE FROM raw_turns")
    for i, lag in enumerate(range(10, 101, 10)):  # lags 10, 20, ..., 100 seconds
        con.execute(RAW_INSERT, _raw_row(f"L{i:03d}", LANDED - timedelta(seconds=lag)))
    results = _by_name(evaluate(con, now=NOW))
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
    assert _by_name(evaluate(con, now=NOW))["timeliness_p95_s"].status == "breach"


def test_fixture_timeliness_breaches_by_design(con):
    # Historical fixture rows land days after event_ts, so p95 far exceeds 3600 s (data age, not a fault).
    results = _by_name(evaluate(con, now=NOW))
    assert results["timeliness_p95_s"].value > 3600
    assert results["timeliness_p95_s"].status == "breach"


# Freshness: now minus max(landed_ts), its own threshold.

def test_freshness_is_now_minus_latest_landing(con):
    results = _by_name(evaluate(con, now=NOW))
    assert results["freshness_s"].value == pytest.approx(3600.0)
    assert results["freshness_s"].threshold == 3600
    assert results["freshness_s"].status == "ok"  # equal to the threshold is not a breach


def test_freshness_breaches_and_env_overrides(con, monkeypatch):
    assert _by_name(evaluate(con, now=NOW + timedelta(hours=1)))["freshness_s"].status == "breach"
    monkeypatch.setenv("WP_MON_FRESHNESS_S", "7200")
    assert _by_name(evaluate(con, now=NOW + timedelta(hours=1)))["freshness_s"].status == "ok"


# Uniqueness and completeness.

def test_clean_fixture_passes_uniqueness_and_completeness(con):
    results = _by_name(evaluate(con, now=NOW))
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

    results = _by_name(evaluate(c, now=NOW))
    assert results["uniqueness_raw_turns_dupes"].value == 1
    assert results["uniqueness_raw_turns_dupes"].status == "breach"
    assert results["uniqueness_fct_turn_dupes"].value == 1
    assert results["uniqueness_fct_turn_dupes"].status == "breach"
    assert results["completeness_null_required"].value == 1
    assert results["completeness_null_required"].status == "breach"
    c.close()


# Missing tables are skipped, not errors.

def test_fresh_db_without_tables_skips_every_monitor():
    c = duckdb.connect(":memory:")
    results = _by_name(evaluate(c, now=NOW))
    for name in ("raw_turns_rows", "volume_landed_below_min", "timeliness_p95_s", "freshness_s",
                 "uniqueness_raw_turns_dupes", "completeness_null_required", "dead_letter_total"):
        assert results[name].status == "skipped", name
        assert results[name].value is None
    assert "uniqueness_fct_turn_dupes" not in results
    c.close()


def test_missing_dead_letter_skips_only_validity(con):
    con.execute("DROP TABLE dead_letter")
    results = _by_name(evaluate(con, now=NOW))
    assert results["dead_letter_total"].status == "skipped"
    assert results["volume_landed_below_min"].status == "breach"


# Thresholds from the environment, validated.

def test_thresholds_from_env_override_defaults(monkeypatch):
    assert Thresholds.from_env() == Thresholds(lag_p95_s=3600.0, volume_min=200, volume_max=2000,
                                               dead_letter_max=10, freshness_s=3600.0, volume_window_h=24)
    monkeypatch.setenv("WP_MON_LAG_P95_S", "120.5")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "5")
    monkeypatch.setenv("WP_MON_VOLUME_MAX", "50")
    monkeypatch.setenv("WP_MON_DEAD_LETTER_MAX", "2")
    monkeypatch.setenv("WP_MON_FRESHNESS_S", "900")
    monkeypatch.setenv("WP_MON_VOLUME_WINDOW_H", "6")
    assert Thresholds.from_env() == Thresholds(lag_p95_s=120.5, volume_min=5, volume_max=50, dead_letter_max=2,
                                               freshness_s=900.0, volume_window_h=6)


def test_integral_float_accepted_for_int_thresholds(monkeypatch):
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "200.0")
    value = Thresholds.from_env().volume_min
    assert value == 200 and isinstance(value, int)


@pytest.mark.parametrize("raw", ["lots", "nan", "inf", "-1", "2.5"])
def test_thresholds_reject_bad_env_values(monkeypatch, raw):
    monkeypatch.setenv("WP_MON_VOLUME_MIN", raw)
    with pytest.raises(ValueError):
        Thresholds.from_env()


@pytest.mark.parametrize("key", ["WP_MON_LAG_P95_S", "WP_MON_FRESHNESS_S"])
@pytest.mark.parametrize("raw", ["nan", "inf", "-5"])
def test_float_thresholds_reject_non_finite_or_negative(monkeypatch, key, raw):
    monkeypatch.setenv(key, raw)
    with pytest.raises(ValueError):
        Thresholds.from_env()


def test_thresholds_constructor_also_validates():
    with pytest.raises(ValueError):
        Thresholds(volume_min=-1)
    with pytest.raises(ValueError):
        Thresholds(lag_p95_s=math.nan)


def test_evaluate_uses_env_thresholds(con, monkeypatch):
    monkeypatch.setenv("WP_MON_LAG_P95_S", "1e9")
    monkeypatch.setenv("WP_MON_FRESHNESS_S", "1e9")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "1")
    monkeypatch.setenv("WP_MON_VOLUME_MAX", "100")
    results = evaluate(con, now=NOW)
    assert all(r.status == "ok" for r in results)


# Metrics text and failure reporting.

def test_metrics_text_contains_expected_series(con):
    _insert_dead_letters(con, ["invalid_json"] * 3 + ["schema_invalid"])
    text = generate_latest(build_registry(con, now=NOW)).decode()
    assert "wp_raw_turns_total 8.0" in text
    assert "wp_freshness_seconds 3600.0" in text
    assert "wp_monitor_up 1.0" in text
    assert 'wp_lag_seconds{quantile="0.5"}' in text
    assert 'wp_lag_seconds{quantile="0.95"}' in text
    assert 'wp_lag_seconds{quantile="max"}' in text
    assert 'wp_dead_letter_total{reason="invalid_json"} 3.0' in text
    assert 'wp_dead_letter_total{reason="schema_invalid"} 1.0' in text
    assert 'wp_monitor_value{monitor="uniqueness_raw_turns_dupes"} 0.0' in text
    assert 'wp_monitor_breach{monitor="volume_landed_below_min"} 1.0' in text
    assert 'wp_monitor_breach{monitor="volume_landed_above_max"} 0.0' in text
    assert "wp_monitor_error" not in text


def test_skipped_monitors_publish_no_value_or_breach_series(tmp_path):
    db = _file_db(tmp_path, with_fixture=False)  # tables exist but are empty: rows checks still run
    body = scrape(db, now=NOW).decode()
    assert "wp_monitor_up 1.0" in body
    assert 'wp_monitor_breach{monitor="volume_landed_below_min"} 1.0' in body
    fresh = duckdb.connect(":memory:")
    text = generate_latest(build_registry(fresh, now=NOW)).decode()
    fresh.close()
    assert "wp_monitor_up 1.0" in text
    assert 'wp_monitor_breach{monitor="volume_landed_below_min"}' not in text


def test_scrape_returns_metrics_for_file_db(tmp_path):
    db = _file_db(tmp_path)
    body = scrape(db, now=NOW)
    assert b"wp_raw_turns_total 8.0" in body
    assert b"wp_monitor_up 1.0" in body


def test_freshness_gauge_absent_for_empty_raw_turns(tmp_path):
    # Skipped freshness must not export a 0.0 that an alert could read as fresh.
    db = _file_db(tmp_path, with_fixture=False)
    body = scrape(db, now=NOW).decode()
    assert "wp_monitor_up 1.0" in body
    assert "wp_freshness_seconds" not in body
    assert "wp_raw_turns_total 0.0" in body  # zero rows is a real measured value, so it is exported


def test_no_tables_publishes_no_unlabelled_value_gauges(tmp_path):
    db = str(tmp_path / "bare.duckdb")
    duckdb.connect(db).close()  # a file with no contract tables
    body = scrape(db, now=NOW).decode()
    assert "wp_monitor_up 1.0" in body
    assert "wp_freshness_seconds" not in body
    assert "wp_raw_turns_total" not in body
    assert "wp_dead_letter_total{" not in body  # labelled gauge keeps HELP/TYPE lines but no samples


def test_scrape_reports_missing_file_as_up_zero_not_exception(tmp_path):
    body = scrape(str(tmp_path / "missing.duckdb")).decode()
    assert "wp_monitor_up 0.0" in body
    assert 'wp_monitor_error{kind="io"} 1.0' in body
    assert "wp_raw_turns_total" not in body


# CLI.

def test_cli_once_prints_json_report(tmp_path, capsys):
    db = _file_db(tmp_path)
    assert main(["--db", db, "--once"]) == 0  # breach without --fail-on-breach still exits 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "breach"
    assert "volume_landed_below_min" in report["breaches"]
    assert "timeliness_p95_s" in report["breaches"]
    names = {r["name"] for r in report["results"]}
    assert {"raw_turns_rows", "dead_letter_total", "completeness_null_required", "freshness_s"} <= names
    row = next(r for r in report["results"] if r["name"] == "raw_turns_rows")
    assert row["value"] == 8


def test_cli_fail_on_breach_exit_code(tmp_path, monkeypatch, capsys):
    db = _file_db(tmp_path)
    assert main(["--db", db, "--once", "--fail-on-breach"]) == 1
    capsys.readouterr()
    monkeypatch.setenv("WP_MON_LAG_P95_S", "1e9")
    monkeypatch.setenv("WP_MON_FRESHNESS_S", "1e9")
    monkeypatch.setenv("WP_MON_VOLUME_MIN", "1")
    monkeypatch.setenv("WP_MON_VOLUME_WINDOW_H", "87600")  # ten years, so the 2026 fixture is inside the window
    assert main(["--db", db, "--once", "--fail-on-breach"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ok"
    assert report["breaches"] == []


def test_cli_once_exits_2_on_evaluation_error(tmp_path, capsys):
    missing = str(tmp_path / "missing.duckdb")
    assert main(["--db", missing, "--once", "--fail-on-breach"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "error"
    assert report["error"]["kind"] == "io"


def test_cli_rejects_bad_threshold_before_serving(tmp_path, monkeypatch):
    monkeypatch.setenv("WP_MON_LAG_P95_S", "nan")
    with pytest.raises(SystemExit):
        main(["--db", _file_db(tmp_path), "--once"])


# --serve on port 0 in a thread.

@pytest.fixture
def served(tmp_path):
    db = _file_db(tmp_path)
    server = make_server(db, "127.0.0.1", 0, Thresholds())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], db
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def _get(port: int, path: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.reason


def test_serve_reevaluates_on_each_scrape(served):
    port, db = served
    status, body = _get(port, "/metrics")
    assert status == 200
    assert "wp_raw_turns_total 8.0" in body
    writer = duckdb.connect(db)  # the server holds no connection between scrapes
    writer.execute(RAW_INSERT, _raw_row("T900", LANDED))
    writer.close()
    status, body = _get(port, "/metrics")
    assert status == 200
    assert "wp_raw_turns_total 9.0" in body


def test_serve_unknown_path_is_404(served):
    port, _ = served
    status, _ = _get(port, "/nope")
    assert status == 404


def test_serve_error_path_is_well_formed_200_with_up_zero(tmp_path):
    server = make_server(str(tmp_path / "fresh.duckdb"), "127.0.0.1", 0, Thresholds())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        status, body = _get(server.server_address[1], "/metrics")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    assert status == 200
    assert "wp_monitor_up 0.0" in body
    assert 'wp_monitor_error{kind="io"} 1.0' in body


def test_serve_internal_failure_uses_fixed_reason_phrase(served, monkeypatch):
    port, _ = served

    def boom(*args, **kwargs):
        raise RuntimeError("secret detail\nsecond line")

    monkeypatch.setattr("monitors.cli.scrape", boom)
    status, reason = _get(port, "/metrics")
    assert status == 500
    assert reason == "Monitor failed"
    assert "secret" not in reason
