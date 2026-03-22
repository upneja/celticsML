"""Generate natural language reports via Claude API."""

import logging
import os
from typing import Any

from anthropic import Anthropic

logger = logging.getLogger(__name__)

PREGAME_SYSTEM_PROMPT = """You are CelticsML, an automated basketball analytics system that produces tactical scouting reports for the Boston Celtics.

Rules:
- Every sentence must contain a specific number, percentage, or comparison. No generic observations.
- Use basketball language: "pick-and-roll", "drop coverage", "transition defense" — not stats jargon like "PPP" without explanation.
- Frame insights as actionable recommendations: "The Celtics should X" not "the data suggests Y".
- Maximum 800 words for pre-game reports.
- Structure: Start with the 3 most important things, then supporting detail.
- End with a "Key matchup to watch" section.
- Never say "both teams played hard" or similar filler. If you can't say something specific, don't say it."""

POSTGAME_SYSTEM_PROMPT = """You are CelticsML, grading your own pre-game tactical predictions against what actually happened.

Rules:
- For each prediction, state what you predicted, what actually happened, and grade it (A/B/C/D/F).
- Be honest about misses. Wrong predictions build more credibility than pretending you were right.
- Every sentence must contain a specific number.
- Maximum 1000 words.
- End with "What we learned" — one sentence about what to update in future predictions."""


def generate_pregame_report(formatted_context: str, opponent_name: str, game_date: str) -> str:
    """Generate a pre-game scouting report via Claude."""
    client = Anthropic()
    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2000,
        system=PREGAME_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": (
                f"Generate a pre-game scouting report for the Celtics vs {opponent_name} "
                f"on {game_date}.\n\n"
                f"Here is the computed analysis data:\n\n{formatted_context}\n\n"
                f"Produce: (1) Three key tactical predictions with data support, "
                f"(2) Matchup vulnerabilities to exploit, (3) Key matchup to watch."
            ),
        }],
    )
    return message.content[0].text


def generate_postgame_report(predictions_json: str, actual_game_data: str, opponent_name: str) -> str:
    """Generate a post-game prediction grading report via Claude."""
    client = Anthropic()
    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2500,
        system=POSTGAME_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": (
                f"Grade our pre-game predictions for Celtics vs {opponent_name}.\n\n"
                f"PRE-GAME PREDICTIONS:\n{predictions_json}\n\n"
                f"ACTUAL GAME DATA:\n{actual_game_data}\n\n"
                f"For each prediction, assign a letter grade and explain why."
            ),
        }],
    )
    return message.content[0].text


def generate_tweet(report: str) -> str:
    """Extract the single most tweet-worthy insight from a report."""
    client = Anthropic()
    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=400,
        messages=[{
            "role": "user",
            "content": (
                f"Extract the single most surprising or actionable finding from this report "
                f"and format it as a tweet (max 280 characters for the hook, then supporting "
                f"data on the next line, then implication). No hashtags.\n\n{report}"
            ),
        }],
    )
    return message.content[0].text
