"""Heuristic play-type classifier for PBP possessions.

Classifies into 6 types: Transition, Isolation, Post-up, Spot-up, Cut/Putback, Other.
"""

import re

POSTUP_PATTERNS = re.compile(r"(hook shot|fadeaway|post up|turnaround|back down)", re.IGNORECASE)
CUT_PATTERNS = re.compile(r"(cutting|alley oop|putback|tip shot|dunk shot.*assist)", re.IGNORECASE)
DRIVING_PATTERNS = re.compile(r"(driving|floating|finger roll|running)", re.IGNORECASE)

TRANSITION_MAX_SECONDS = 8.0
TRANSITION_START_TYPES = {"LiveBallTurnover", "OffLiveFreeThrow", "FieldGoalMissed"}


def classify_play_type(
    possession_seconds: float,
    start_type: str,
    action_description: str,
    has_assist: bool,
    is_offensive_rebound: bool,
) -> str:
    desc = action_description or ""

    if possession_seconds <= TRANSITION_MAX_SECONDS and start_type in TRANSITION_START_TYPES:
        return "Transition"

    if is_offensive_rebound:
        return "Cut/Putback"
    if CUT_PATTERNS.search(desc):
        return "Cut/Putback"

    if POSTUP_PATTERNS.search(desc):
        return "Post-up"

    if DRIVING_PATTERNS.search(desc):
        if not has_assist:
            return "Isolation"
        return "Other"

    if has_assist and possession_seconds > TRANSITION_MAX_SECONDS:
        return "Spot-up"

    if not has_assist and possession_seconds > 7.0:
        return "Isolation"

    return "Other"
