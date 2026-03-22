#!/usr/bin/env python3
"""Generate a pre-game scouting report for the next Celtics game.

Usage: python scripts/pregame.py [--opponent NYK] [--no-claude]
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data.ingest import NBADataClient
from data.schedule import find_next_celtics_game, get_opponent_game_ids
from analysis.playbook import build_opponent_playbook
from output.formatter import format_pregame_context
from output.reports import generate_pregame_report, generate_tweet
from utils.constants import (
    CELTICS_TEAM_ID, TEAM_IDS, OUTPUT_DIR, LOGS_DIR, DATA_DIR,
)

logger = logging.getLogger("pregame")


def main():
    parser = argparse.ArgumentParser(description="Generate pre-game scouting report")
    parser.add_argument("--opponent", type=str, help="Opponent abbreviation (e.g., NYK)")
    parser.add_argument("--no-claude", action="store_true", help="Skip Claude report generation")
    parser.add_argument("--games", type=int, default=10, help="Number of recent opponent games to analyze")
    args = parser.parse_args()

    # Ensure directories exist BEFORE setting up file logging
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOGS_DIR / f"pregame_{datetime.now():%Y%m%d_%H%M%S}.log"),
        ],
    )

    client = NBADataClient()

    if args.opponent:
        opponent_abbrev = args.opponent.upper()
        opponent_id = TEAM_IDS.get(opponent_abbrev)
        if not opponent_id:
            logger.error(f"Unknown team: {opponent_abbrev}")
            sys.exit(1)
        game_date = datetime.now().strftime("%Y-%m-%d")
        game_id = None
    else:
        logger.info("Fetching schedule...")
        schedule = client.get_schedule()
        next_game = find_next_celtics_game(schedule)
        if not next_game:
            logger.error("No upcoming Celtics game found")
            sys.exit(1)
        opponent_abbrev = next_game["opponent"]
        opponent_id = TEAM_IDS.get(opponent_abbrev)
        game_date = next_game["date"]
        game_id = next_game["game_id"]
        logger.info(f"Next game: BOS vs {opponent_abbrev} on {game_date}")

    # Fetch opponent data
    logger.info(f"Fetching {opponent_abbrev} game log...")
    game_log = client.get_team_game_log(opponent_id)
    recent_game_ids = get_opponent_game_ids(game_log, n=args.games)
    logger.info(f"Analyzing {len(recent_game_ids)} recent {opponent_abbrev} games")

    logger.info("Fetching Synergy play types...")
    synergy = client.get_synergy_play_types(opponent_id)

    logger.info("Fetching shot charts...")
    all_shots = []
    for gid in recent_game_ids:
        try:
            shots = client.get_shot_chart(gid, team_id=opponent_id)
            all_shots.extend(shots)
        except Exception as e:
            logger.warning(f"Failed to get shot chart for {gid}: {e}")

    logger.info("Fetching play-by-play...")
    all_pbp = []
    for gid in recent_game_ids:
        try:
            pbp = client.get_play_by_play(gid)
            all_pbp.extend(pbp)
        except Exception as e:
            logger.warning(f"Failed to get PBP for {gid}: {e}")

    logger.info("Building opponent playbook...")
    playbook = build_opponent_playbook(
        synergy_data=synergy, shot_chart=all_shots,
        play_by_play=all_pbp, team_tricode=opponent_abbrev,
    )

    output_path = OUTPUT_DIR / f"pregame_{opponent_abbrev}_{game_date}.json"
    output_path.write_text(json.dumps(playbook, indent=2, default=str))
    logger.info(f"Raw analysis saved: {output_path}")

    if not args.no_claude:
        logger.info("Generating report via Claude...")
        context = format_pregame_context(playbook)
        report = generate_pregame_report(context, opponent_abbrev, game_date)

        report_path = OUTPUT_DIR / f"pregame_{opponent_abbrev}_{game_date}.md"
        report_path.write_text(report)
        logger.info(f"Report saved: {report_path}")

        tweet = generate_tweet(report)
        tweet_path = OUTPUT_DIR / f"pregame_{opponent_abbrev}_{game_date}_tweet.txt"
        tweet_path.write_text(tweet)
        logger.info(f"Tweet saved: {tweet_path}")

        print("\n" + "=" * 60)
        print("PRE-GAME REPORT")
        print("=" * 60)
        print(report)
        print("\n" + "=" * 60)
        print("TWEET")
        print("=" * 60)
        print(tweet)
    else:
        logger.info("Skipping Claude generation (--no-claude)")
        context = format_pregame_context(playbook)
        print("\n" + "=" * 60)
        print("RAW ANALYSIS CONTEXT")
        print("=" * 60)
        print(context)

    endpoints_hit = len(recent_game_ids) * 2 + 2
    logger.info(f"Done. Endpoints hit: ~{endpoints_hit}. Report generated: {not args.no_claude}")


if __name__ == "__main__":
    main()
