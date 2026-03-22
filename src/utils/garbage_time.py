"""Garbage time filter replicating Cleaning the Glass methodology."""

from utils.constants import GARBAGE_TIME_THRESHOLDS, GARBAGE_TIME_MAX_STARTERS


def is_garbage_time(period: int, seconds_remaining: float, margin: int, combined_starters: int) -> bool:
    if period < 4:
        return False
    if combined_starters > GARBAGE_TIME_MAX_STARTERS:
        return False
    for min_seconds, min_margin in GARBAGE_TIME_THRESHOLDS:
        if seconds_remaining >= min_seconds:
            return margin >= min_margin
    return margin >= GARBAGE_TIME_THRESHOLDS[-1][1]
