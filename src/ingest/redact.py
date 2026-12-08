"""Redaction (contract rule 3). Applied to text before any write.

Heuristic patterns; the contract pins only the four tokens and the fixtures.
Known limit: a short phrase like "1 more way" can look like an address.
"""
import re

_STREET = (
    r"(?:street|st|road|rd|avenue|ave|drive|dr|lane|ln|court|ct|place|pl|way|tce|terrace|cl|close"
    r"|hwy|highway|cres|crescent|pde|parade|blvd|boulevard|gr|grove)"
)
_STATE = r"(?:nsw|vic|qld|sa|wa|tas|act|nt)"
_NOT_NAME = r"(?!(?:years?|months?|weeks?|days?|hours?|times?|dollars?|percent|payments?)\b)"
_WORD = r"[a-z][a-z'’-]*"

_I = re.IGNORECASE

_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    # BSB 000-000 account 00000000 -> one token, no digits left
    (
        re.compile(
            r"\bBSB[\s:#-]*\d{3}-?\d{3}\b[\s,;]*"
            r"(?:acc(?:ount|t)?\.?[\s:#-]*(?:number|no\.?|#)?[\s:#-]*)?\d{6,10}\b",
            _I,
        ),
        "[ACCOUNT]",
    ),
    # phone: AU formats, +CC international, 00 international prefix, 3-3-4; not part of a date or time
    (
        re.compile(
            r"(?<![\w+/$.-])(?:\+61[\s-]?\(?0?\)?\d(?:[\s-]?\d){8}"
            r"|\+[1-9]\d?\d?[\s-]?(?:\(\d{1,4}\)[\s-]?)?\d(?:[\s-]?\d){6,11}"
            r"|00[1-9]\d?\d?[\s-]?\d(?:[\s-]?\d){6,11}"
            r"|\d{3}[ -]\d{3}[ -]\d{4}"
            r"|\(0\d\)[\s-]?\d{4}[\s-]?\d{4}"
            r"|0\d(?:[\s-]?\d){8})(?![\d:/])"
        ),
        "[PHONE]",
    ),
    # card / account: spaced or dashed 4-4-4(-4), or one run of 8-19 digits (not amounts, not decimals)
    (re.compile(r"(?<![\d$.,/:-])\d{4}(?:[ -]\d{4}){2,3}(?![\d]|[.,]\d)"), "[ACCOUNT]"),
    (re.compile(r"(?<![\d$.,/:-])\d{8,19}(?![\d]|[.,]\d)"), "[ACCOUNT]"),
    # street address, optional ", Suburb STATE 1234"
    (
        re.compile(
            r"(?<![\w$.,/-])(?:\d+[a-z]?/)?\d+[a-z]?\s+" + _NOT_NAME + _WORD
            + rf"(?:\s+{_WORD}){{0,2}}?\s+{_STREET}\b\.?"
            + rf"(?:,\s*(?:{_WORD}(?:\s+{_WORD}){{0,2}}\s+)?{_STATE}\s+\d{{4}})?",
            _I,
        ),
        "[ADDRESS]",
    ),
]


def redact(text: str) -> str:
    for pattern, token in _RULES:
        text = pattern.sub(token, text)
    return text
