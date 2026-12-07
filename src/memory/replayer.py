"""Replay a JSONL file as a contract Source, optionally paced like a live queue."""
import time
from collections.abc import Callable, Iterator
from pathlib import Path


class Replayer:
    """Yields raw lines in file order, unvalidated (lane A's ingest validates).

    `delay` seconds are waited between lines (not before the first or after the last).
    `sleep` is injectable for tests.
    """

    def __init__(self, path: str | Path, delay: float = 0.0, name: str = "replay",
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.path = Path(path)
        self.delay = delay
        self.name = name
        self._sleep = sleep

    def lines(self) -> Iterator[str]:
        first = True
        with self.path.open() as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                if not first and self.delay > 0:
                    self._sleep(self.delay)
                first = False
                yield line
