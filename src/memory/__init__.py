"""Lane C: replayer source and per-customer memory compaction.

Caller note: `apply_turn` is idempotent only for a turn still in `recent_turns`. A turn already folded
into the summary is counted again unless it is deduplicated upstream (README rule 2) or its turn_id is
passed in `seen` (a required keyword argument).
"""
from memory.compaction import apply_turn, build_all, build_memory
from memory.replayer import Replayer

__all__ = ["Replayer", "apply_turn", "build_all", "build_memory"]
