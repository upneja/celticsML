"""Find upcoming Celtics games, opponent info, and ref assignments."""

import logging
from datetime import datetime, timedelta
from typing import Any

from utils.constants import CELTICS_TEAM_ID, CELTICS_ABBREVIATION, TEAM_ID_TO_ABBREV

logger = logging.getLogger(__name__)


def find_next_celtics_game(schedule: dict) -> dict | None:
    """Find the next unplayed Celtics game from the schedule JSON."""
    today = datetime.now().strftime("%m/%d/%Y")
    game_dates = schedule.get("leagueSchedule", {}).get("gameDates", [])

    for game_date in game_dates:
        for game in game_date.get("games", []):
            home = game.get("homeTeam", {}).get("teamTricode", "")
            away = game.get("awayTeam", {}).get("teamTricode", "")
            status = game.get("gameStatusText", "")

            if CELTICS_ABBREVIATION in (home, away) and "Final" not in status:
                return {
                    "game_id": game.get("gameId", ""),
                    "date": game_date.get("gameDate", ""),
                    "home_team": home,
                    "away_team": away,
                    "is_home": home == CELTICS_ABBREVIATION,
                    "opponent": away if home == CELTICS_ABBREVIATION else home,
                    "status": status,
                }
    return None


def find_recent_games(game_log: list[dict], n: int = 10) -> list[dict]:
    """Get the N most recent games from a team game log."""
    sorted_games = sorted(game_log, key=lambda g: g.get("GAME_DATE", ""), reverse=True)
    return sorted_games[:n]


def get_opponent_game_ids(game_log: list[dict], n: int = 10) -> list[str]:
    """Get game IDs for the N most recent games."""
    recent = find_recent_games(game_log, n)
    return [g["GAME_ID"] for g in recent if "GAME_ID" in g]
