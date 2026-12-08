"""Data-quality monitors (issue #24) as pure functions over a DuckDB connection.

Every check returns MonitorResult rows with a value, an optional threshold and a status ok / breach / skipped.

Timeliness: lag = landed_ts - event_ts. On historical or synthetic data this is data age, not pipeline latency:
the fixture rows in src/contract/fixtures/raw_turns.csv land on 2026-06-10 with event_ts in May and June 2026,
so timeliness_p95_s breaches with default thresholds by design. For demos, raise WP_MON_LAG_P95_S. The
freshness check (now minus the latest landed_ts) is the operational signal; it has its own threshold.

Volume counts rows landed within a window (default 24 h), so it reflects current ingest rather than history.

A monitor whose table is missing is skipped (status "skipped", value None), not an error; but the
monitor `required_tables_missing` breaches when raw_turns or dead_letter is absent, so an empty DB is never "ok". Each evaluation
that reaches DuckDB but finds a table absent reports skipped for that monitor only.

Thresholds come from the environment (see Thresholds.from_env):
  WP_MON_LAG_P95_S, WP_MON_FRESHNESS_S, WP_MON_VOLUME_MIN, WP_MON_VOLUME_MAX,
  WP_MON_VOLUME_WINDOW_H, WP_MON_DEAD_LETTER_MAX
"""
from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import duckdb

# Reasons listed in src/contract/ddl.sql; reported even when a reason has zero rows.
KNOWN_REASONS = ("invalid_json", "schema_invalid", "turn_id_conflict")
# NOT NULL columns of raw_turns (contract DDL).
REQUIRED_COLUMNS = ("turn_id", "conversation_id", "customer_id", "event_ts", "landed_ts",
                    "channel", "speaker", "text_redacted", "payload_hash")

# (field, env var, whole number?)
_ENV_FIELDS = (
    ("lag_p95_s", "WP_MON_LAG_P95_S", False),
    ("freshness_s", "WP_MON_FRESHNESS_S", False),
    ("volume_min", "WP_MON_VOLUME_MIN", True),
    ("volume_max", "WP_MON_VOLUME_MAX", True),
    ("volume_window_h", "WP_MON_VOLUME_WINDOW_H", True),
    ("dead_letter_max", "WP_MON_DEAD_LETTER_MAX", True),
)


def _check_number(label: str, value, whole: bool) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number, got {value!r}")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} must be finite and non-negative, got {value!r}")
    if whole and not float(value).is_integer():
        raise ValueError(f"{label} must be a whole number, got {value!r}")


@dataclass(frozen=True)
class Thresholds:
    lag_p95_s: float = 3600.0
    volume_min: int = 200
    volume_max: int = 2000
    dead_letter_max: int = 10
    freshness_s: float = 3600.0
    volume_window_h: int = 24

    def __post_init__(self) -> None:
        for name, _env, whole in _ENV_FIELDS:
            _check_number(name, getattr(self, name), whole)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Thresholds:
        source = os.environ if env is None else env
        values: dict[str, float | int] = {}
        for name, env_key, whole in _ENV_FIELDS:
            raw = source.get(env_key)
            if raw is None or not raw.strip():
                continue
            try:
                number: float = float(raw)
            except ValueError:
                raise ValueError(f"{env_key} must be a number, got {raw!r}") from None
            _check_number(env_key, number, whole)
            values[name] = int(number) if whole else number
        return cls(**values)


@dataclass
class MonitorResult:
    name: str
    value: float | None
    threshold: float | None
    status: str  # "ok" | "breach" | "skipped"
    labels: dict[str, str] = field(default_factory=dict)


def _result(name, value, threshold, breached, labels=None) -> MonitorResult:
    return MonitorResult(name=name, value=float(value), threshold=None if threshold is None else float(threshold),
                         status="breach" if breached else "ok", labels=dict(labels or {}))


def _skipped(name, labels=None) -> MonitorResult:
    return MonitorResult(name=name, value=None, threshold=None, status="skipped", labels=dict(labels or {}))


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _table_exists(con: duckdb.DuckDBPyConnection, table: str) -> bool:
    count = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'main' AND table_name = ?", [table]
    ).fetchone()[0]
    return count > 0


RAW_MONITORS = ("raw_turns_rows", "volume_landed_window", "volume_landed_below_min", "volume_landed_above_max",
                "timeliness_p50_s", "timeliness_p95_s", "timeliness_max_s", "freshness_s",
                "uniqueness_raw_turns_dupes", "completeness_null_required")


def evaluate(con: duckdb.DuckDBPyConnection, thresholds: Thresholds | None = None,
             now: datetime | None = None) -> list[MonitorResult]:
    """Run every monitor. Read-only: issues SELECTs only.

    Thresholds default to the environment. `now` (naive UTC) defaults to the clock; tests pin it.
    """
    t = Thresholds.from_env() if thresholds is None else thresholds
    clock = _utc_now() if now is None else now
    results: list[MonitorResult] = []
    # Required tables: a database without them is unhealthy, not "ok with everything skipped".
    missing = sum(not _table_exists(con, t_) for t_ in ("raw_turns", "dead_letter"))
    results.append(_result("required_tables_missing", float(missing), 0.0, missing > 0))

    if _table_exists(con, "raw_turns"):
        results += _volume(con, t, clock)
        results += _timeliness(con, t)
        results += _freshness(con, t, clock)
        results += _raw_uniqueness(con)
        results += _completeness(con)
        if _table_exists(con, "fct_turn"):  # fct_turn is built by dbt (lane B); checked only when present
            results += _fct_uniqueness(con)
    else:
        results += [_skipped(name) for name in RAW_MONITORS]

    if _table_exists(con, "dead_letter"):
        results += _validity(con, t)
    else:
        results += [_skipped("dead_letter_total")]
        results += [_skipped(f"dead_letter_{reason}", {"reason": reason}) for reason in KNOWN_REASONS]
    return results


def _volume(con, t: Thresholds, clock: datetime) -> list[MonitorResult]:
    (total,) = con.execute("SELECT count(*) FROM raw_turns").fetchone()
    cutoff = clock - timedelta(hours=t.volume_window_h)
    (landed,) = con.execute("SELECT count(*) FROM raw_turns WHERE landed_ts >= ?", [cutoff]).fetchone()
    return [
        _result("raw_turns_rows", total, None, False),
        _result("volume_landed_window", landed, None, False, {"window_h": str(t.volume_window_h)}),
        _result("volume_landed_below_min", landed, t.volume_min, landed < t.volume_min),
        _result("volume_landed_above_max", landed, t.volume_max, landed > t.volume_max),
    ]


def _timeliness(con, t: Thresholds) -> list[MonitorResult]:
    # lag = landed_ts - event_ts in seconds; an empty table reports 0.0.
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


def _freshness(con, t: Thresholds, clock: datetime) -> list[MonitorResult]:
    (latest,) = con.execute("SELECT max(landed_ts) FROM raw_turns").fetchone()
    if latest is None:  # no rows: the volume monitors already breach, so freshness is not meaningful
        return [_skipped("freshness_s")]
    age = (clock - latest).total_seconds()
    return [_result("freshness_s", age, t.freshness_s, age > t.freshness_s)]


def _validity(con, t: Thresholds) -> list[MonitorResult]:
    by_reason = {reason: 0 for reason in KNOWN_REASONS}
    for reason, count in con.execute("SELECT reason, count(*) FROM dead_letter GROUP BY reason").fetchall():
        by_reason[reason] = count
    total = sum(by_reason.values())
    results = [_result("dead_letter_total", total, t.dead_letter_max, total > t.dead_letter_max)]
    for reason in sorted(by_reason):
        results.append(_result(f"dead_letter_{reason}", by_reason[reason], None, False, {"reason": reason}))
    return results


def _raw_uniqueness(con) -> list[MonitorResult]:
    (dupes,) = con.execute("SELECT count(*) - count(DISTINCT turn_id) FROM raw_turns").fetchone()
    return [_result("uniqueness_raw_turns_dupes", dupes, 0, dupes > 0)]


def _fct_uniqueness(con) -> list[MonitorResult]:
    (dupes,) = con.execute("SELECT count(*) - count(DISTINCT turn_id) FROM fct_turn").fetchone()
    return [_result("uniqueness_fct_turn_dupes", dupes, 0, dupes > 0)]


def _completeness(con) -> list[MonitorResult]:
    counts = ", ".join(f"count(*) - count({column})" for column in REQUIRED_COLUMNS)
    nulls = sum(con.execute(f"SELECT {counts} FROM raw_turns").fetchone())
    return [_result("completeness_null_required", nulls, 0, nulls > 0)]
