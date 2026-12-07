from datetime import UTC, datetime

TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def fmt_ts(ts: datetime) -> str:
    """Format a UTC timestamp (aware or naive-UTC) as YYYY-MM-DDTHH:MM:SSZ."""
    if ts.tzinfo is not None:
        ts = ts.astimezone(UTC).replace(tzinfo=None)
    return ts.strftime(TS_FORMAT)
