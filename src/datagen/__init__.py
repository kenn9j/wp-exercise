"""Seeded synthetic data generator (issue #8): history.jsonl, replay.jsonl and defects.json."""
from datagen.generate import Dataset, generate
from datagen.output import manifest, write_dataset
from datagen.plan import DEFECTS, PII_KINDS

__all__ = ["DEFECTS", "PII_KINDS", "Dataset", "generate", "manifest", "write_dataset"]
