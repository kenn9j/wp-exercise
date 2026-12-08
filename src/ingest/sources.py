from collections.abc import Iterator
from pathlib import Path


class FileSource:
    """Batch source: yields raw lines of a JSONL file, unvalidated."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.name = f"file:{self.path.name}"

    def lines(self) -> Iterator[str]:
        with self.path.open(encoding="utf-8-sig", errors="surrogateescape") as f:
            yield from f
