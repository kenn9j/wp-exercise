"""Monitor results as Prometheus series, in a dedicated CollectorRegistry per evaluation.

Each scrape builds a fresh registry, so no series can go stale. Evaluation failures (missing file, write lock,
catalog errors) are reported as wp_monitor_up 0 with wp_monitor_error{kind}, not as exceptions. Skipped
monitors publish no value or breach series.
"""
from __future__ import annotations

import sys
from datetime import datetime

import duckdb
from prometheus_client import CollectorRegistry, Gauge, generate_latest

from monitors.checks import MonitorResult, Thresholds, evaluate


class EvaluationError(Exception):
    """The database could not be opened or queried. `kind` is one of: io, catalog, duckdb."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


def _error_kind(exc: duckdb.Error) -> str:
    if isinstance(exc, duckdb.CatalogException):
        return "catalog"
    if isinstance(exc, duckdb.IOException):
        return "io"
    return "duckdb"


def run_evaluation(db_path: str, thresholds: Thresholds | None = None,
                   now: datetime | None = None) -> list[MonitorResult]:
    """Open the DuckDB file read-only and evaluate. Raises EvaluationError on any DuckDB failure."""
    try:
        con = duckdb.connect(db_path, read_only=True)
    except duckdb.Error as exc:
        raise EvaluationError(_error_kind(exc), str(exc)) from exc
    try:
        return evaluate(con, thresholds, now)
    except duckdb.Error as exc:
        raise EvaluationError(_error_kind(exc), str(exc)) from exc
    finally:
        con.close()


def render(results: list[MonitorResult] | None = None, error: EvaluationError | None = None) -> CollectorRegistry:
    registry = CollectorRegistry()
    up = Gauge("wp_monitor_up", "1 when the monitors were evaluated, 0 on evaluation error", registry=registry)
    if error is not None or results is None:
        up.set(0.0)
        kind = error.kind if error is not None else "duckdb"
        Gauge("wp_monitor_error", "Evaluation error by kind", ["kind"], registry=registry).labels(kind=kind).set(1.0)
        return registry
    up.set(1.0)

    value = Gauge("wp_monitor_value", "Value of each data-quality monitor", ["monitor"], registry=registry)
    breach = Gauge("wp_monitor_breach", "1 when the monitor is in breach, else 0", ["monitor"], registry=registry)
    lag = Gauge("wp_lag_seconds", "landed_ts minus event_ts in seconds", ["quantile"], registry=registry)
    dead = Gauge("wp_dead_letter_total", "Dead letters by reason", ["reason"], registry=registry)

    # Unlabelled gauges are created only when their monitor produced a value: an unlabelled gauge always
    # exports a sample, so creating it up front would export 0.0 for a skipped monitor.
    rows = freshness = None
    for result in results:
        if result.status == "skipped":
            continue
        value.labels(monitor=result.name).set(result.value)
        breach.labels(monitor=result.name).set(1.0 if result.status == "breach" else 0.0)
        if "quantile" in result.labels:
            lag.labels(quantile=result.labels["quantile"]).set(result.value)
        if "reason" in result.labels:
            dead.labels(reason=result.labels["reason"]).set(result.value)
        if result.name == "raw_turns_rows":
            if rows is None:
                rows = Gauge("wp_raw_turns_total", "Rows in raw_turns", registry=registry)
            rows.set(result.value)
        if result.name == "freshness_s":
            if freshness is None:
                freshness = Gauge("wp_freshness_seconds", "now minus the latest landed_ts, in seconds",
                                  registry=registry)
            freshness.set(result.value)
    return registry


def build_registry(con: duckdb.DuckDBPyConnection, thresholds: Thresholds | None = None,
                   now: datetime | None = None) -> CollectorRegistry:
    """Evaluate an open connection and publish the results into a fresh registry."""
    return render(evaluate(con, thresholds, now))


def scrape(db_path: str, thresholds: Thresholds | None = None, now: datetime | None = None) -> bytes:
    """Exposition text for one scrape. Evaluation errors become wp_monitor_up 0 and are logged to stderr."""
    try:
        body_registry = render(run_evaluation(db_path, thresholds, now))
    except EvaluationError as exc:
        first_line = exc.message.splitlines()[0] if exc.message else ""
        print(f"monitors: evaluation failed ({exc.kind}): {first_line}", file=sys.stderr)
        body_registry = render(error=exc)
    return generate_latest(body_registry)
