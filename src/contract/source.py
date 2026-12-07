"""A source yields raw input lines. Batch loader (lane A) and replayer (lane C) both implement it."""
from collections.abc import Iterator
from typing import Protocol, runtime_checkable


@runtime_checkable
class Source(Protocol):
    name: str

    def lines(self) -> Iterator[str]:
        """Yield raw JSONL lines in arrival order, unvalidated."""
        ...
