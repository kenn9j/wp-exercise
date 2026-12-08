"""Planted defects and PII kinds. These are the counts the generator plants and the tests check."""

DEFECTS: dict[str, int] = {
    "malformed_missing_customer_id": 1,
    "malformed_bad_timestamp": 1,
    "malformed_unknown_speaker": 1,
    "exact_duplicate_lines": 2,
    "out_of_order_swapped_pairs": 3,
    "late_arriving_turn": 1,
    "replay_turn_id_reuse": 1,
}

PII_KINDS: tuple[str, ...] = ("phone", "email", "address", "account")
