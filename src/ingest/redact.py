"""Redaction (contract rule 3). Applied to text before any write."""
import re

_STREET = r"(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Place|Pl|Crescent|Cres|Parade|Pde|Boulevard|Blvd)"

# Order matters: email first, then phone (more specific), then address, then bare account numbers.
_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (
        re.compile(
            r"(?<![\w+])(?:\+61[\s-]?\(?0?\)?\d(?:[\s-]?\d){8}"
            r"|\(0\d\)[\s-]?\d{4}[\s-]?\d{4}"
            r"|0\d(?:[\s-]?\d){8})(?!\d)"
        ),
        "[PHONE]",
    ),
    (re.compile(rf"(?:\d+/)?\d+\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?\s+{_STREET}\b"), "[ADDRESS]"),
    (re.compile(r"(?<![\d.])(?:\d[\s-]?){7,11}\d(?!\d)"), "[ACCOUNT]"),
]


def redact(text: str) -> str:
    for pattern, token in _RULES:
        text = pattern.sub(token, text)
    return text
