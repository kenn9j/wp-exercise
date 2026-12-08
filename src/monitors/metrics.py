"""Monitor results as Prometheus series, in a dedicated CollectorRegistry per evaluation."""
from __future__ import annotations

import duckdb
from prometheus_client import CollectorRegistry, Gauge, generate_latest

from monitors.checks import Thresholds, evaluate


def build_registry(con: duckdb.DuckDBPyConnection, thresholds: Thresholds | None = None) -> CollectorRegistry:
    """Evaluate every monitor and publish the results into a fresh registry."""
    registry = CollectorRegistry()
    value = Gauge("wp_monitor_value", "Value of each data-quality monitor", ["monitor"], registry=registry)
    breach = Gauge("wp_monitor_breach", "1 when the monitor is in breach, else 0", ["monitor"], registry=registry)
    lag = Gauge("wp_lag_seconds", "landed_ts minus event_ts in seconds", ["quantile"], registry=registry)
    dead = Gauge("wp_dead_letter_total", "Dead letters by reason", ["reason"], registry=registry)
    rows = Gauge("wp_raw_turns_total", "Rows in raw_turns", registry=registry)

    for result in evaluate(con, thresholds):
        value.labels(monitor=result.name).set(result.value)
        breach.labels(monitor=result.name).set(1.0 if result.status == "breach" else 0.0)
        if "quantile" in result.labels:
            lag.labels(quantile=result.labels["quantile"]).set(result.value)
        if "reason" in result.labels:
            dead.labels(reason=result.labels["reason"]).set(result.value)
        if result.name == "raw_turns_rows":
            rows.set(result.value)
    return registry


def scrape(db_path: str, thresholds: Thresholds | None = None) -> bytes:
    """Open the DuckDB file read-only, evaluate, and render the exposition text. Closes the connection."""
    con = duckdb.connect(db_path, read_only=True)
    try:
        return generate_latest(build_registry(con, thresholds))
    finally:
        con.close()
