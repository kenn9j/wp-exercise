"""Data-quality monitors (issue #24) as pure functions over a DuckDB connection.

Every check returns MonitorResult rows with a value, an optional threshold and a status ok/breach.
Demo note: the fixture rows in src/contract/fixtures/raw_turns.csv are historical (May and June 2026) and land on
2026-06-10, so the timeliness monitor breaches with default thresholds by design. That is expected, not a bug.

Thresholds come from the environment (see Thresholds.from_env):
  WP_MON_LAG_P95_S, WP_MON_VOLUME_MIN, WP_MON_VOLUME_MAX, WP_MON_DEAD_LETTER_MAX
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

import duckdb

# Reasons listed in src/contract/ddl.sql; reported even when a reason has zero rows.
KNOWN_REASONS = ("invalid_json", "schema_invalid", "turn_id_conflict")
# NOT NULL columns of raw_turns (contract DDL).
REQUIRED_COLUMNS = ("turn_id", "conversation_id", "customer_id", "event_ts", "landed_ts",
                    "channel", "speaker", "text_redacted", "payload_hash")


@dataclass(frozen=True)
class Thresholds:
    lag_p95_s: float = 3600.0
    volume_min: int = 200
    volume_max: int = 2000
    dead_letter_max: int = 10

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Thresholds:
        source = os.environ if env is None else env
        default = cls()
        return cls(
            lag_p95_s=_number(source, "WP_MON_LAG_P95_S", default.lag_p95_s, float),
            volume_min=_number(source, "WP_MON_VOLUME_MIN", default.volume_min, int),
            volume_max=_number(source, "WP_MON_VOLUME_MAX", default.volume_max, int),
            dead_letter_max=_number(source, "WP_MON_DEAD_LETTER_MAX", default.dead_letter_max, int),
        )


def _number(source: Mapping[str, str], key: str, default, cast):
    raw = source.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        return cast(raw)
    except ValueError as exc:
        raise ValueError(f"{key} must be a {cast.__name__}, got {raw!r}") from exc


@dataclass
class MonitorResult:
    name: str
    value: float
    threshold: float | None
    status: str  # "ok" | "breach"
    labels: dict[str, str] = field(default_factory=dict)


def _result(name, value, threshold, breached, labels=None) -> MonitorResult:
    return MonitorResult(name=name, value=float(value), threshold=None if threshold is None else float(threshold),
                         status="breach" if breached else "ok", labels=dict(labels or {}))


def evaluate(con: duckdb.DuckDBPyConnection, thresholds: Thresholds | None = None) -> list[MonitorResult]:
    """Run every monitor. Read-only: issues SELECTs only. Thresholds default to the environment."""
    t = Thresholds.from_env() if thresholds is None else thresholds
    results: list[MonitorResult] = []
    results += _volume(con, t)
    results += _timeliness(con, t)
    results += _validity(con, t)
    results += _uniqueness(con)
    results += _completeness(con)
    return results


def _volume(con, t: Thresholds) -> list[MonitorResult]:
    (rows,) = con.execute("SELECT count(*) FROM raw_turns").fetchone()
    return [
        _result("raw_turns_rows", rows, None, False),
        _result("volume_below_min", rows, t.volume_min, rows < t.volume_min),
        _result("volume_above_max", rows, t.volume_max, rows > t.volume_max),
    ]


def _timeliness(con, t: Thresholds) -> list[MonitorResult]:
    # lag = landed_ts - event_ts in seconds; empty table reports 0.0.
    row = con.execute(
        """
        SELECT quantile_cont(lag, 0.5), quantile_cont(lag, 0.95), max(lag)
        FROM (SELECT epoch(landed_ts) - epoch(event_ts) AS lag FROM raw_turns)
        """
    ).fetchone()
    p50, p95, peak = (0.0 if v is None else v for v in row)
    return [
        _result("timeliness_p50_s", p50, None, False, {"quantile": "0.5"}),
        _result("timeliness_p95_s", p95, t.lag_p95_s, p95 > t.lag_p95_s, {"quantile": "0.95"}),
        _result("timeliness_max_s", peak, None, False, {"quantile": "max"}),
    ]


def _validity(con, t: Thresholds) -> list[MonitorResult]:
    by_reason = {reason: 0 for reason in KNOWN_REASONS}
    for reason, count in con.execute("SELECT reason, count(*) FROM dead_letter GROUP BY reason").fetchall():
        by_reason[reason] = count
    total = sum(by_reason.values())
    results = [_result("dead_letter_total", total, t.dead_letter_max, total > t.dead_letter_max)]
    for reason in sorted(by_reason):
        results.append(_result(f"dead_letter_{reason}", by_reason[reason], None, False, {"reason": reason}))
    return results


def _uniqueness(con) -> list[MonitorResult]:
    (raw_dupes,) = con.execute("SELECT count(*) - count(DISTINCT turn_id) FROM raw_turns").fetchone()
    results = [_result("uniqueness_raw_turns_dupes", raw_dupes, 0, raw_dupes > 0)]
    has_fct = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'fct_turn'"
    ).fetchone()[0] > 0
    if has_fct:  # fct_turn is built by dbt (lane B); checked only when present
        (fct_dupes,) = con.execute("SELECT count(*) - count(DISTINCT turn_id) FROM fct_turn").fetchone()
        results.append(_result("uniqueness_fct_turn_dupes", fct_dupes, 0, fct_dupes > 0))
    return results


def _completeness(con) -> list[MonitorResult]:
    counts = ", ".join(f"count(*) - count({column})" for column in REQUIRED_COLUMNS)
    nulls = sum(con.execute(f"SELECT {counts} FROM raw_turns").fetchone())
    return [_result("completeness_null_required", nulls, 0, nulls > 0)]
