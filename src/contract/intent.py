"""Keyword intent rules (README rule 5). dbt reads the same CSV as a seed."""
import csv
import re
from functools import cache
from pathlib import Path

RULES_CSV = Path(__file__).parent / "seeds" / "intent_rules.csv"


@cache
def rules() -> tuple[tuple[str, re.Pattern[str]], ...]:
    with RULES_CSV.open() as f:
        rows = sorted(csv.DictReader(f), key=lambda r: int(r["priority"]))
    return tuple((r["intent"], re.compile(rf"\b{re.escape(r['keyword'])}\b")) for r in rows)


def classify(text_redacted: str) -> str:
    lowered = text_redacted.lower()
    for intent, pattern in rules():
        if pattern.search(lowered):
            return intent
    return "other"
