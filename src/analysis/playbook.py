"""Opponent playbook builder — computes tactical profiles from raw data."""

import math
from collections import Counter, defaultdict
from typing import Any


def compute_shot_zone_distribution(shots: list[dict]) -> dict:
    """Compute shot frequency and FG% by zone. Returns dict of zone -> {frequency, fg_pct, fga, fgm}."""
    if not shots:
        return {}
    zone_counts = Counter()
    zone_makes = Counter()
    for shot in shots:
        zone = shot.get("SHOT_ZONE_BASIC", "Unknown")
        zone_counts[zone] += 1
        if shot.get("SHOT_MADE_FLAG") == 1:
            zone_makes[zone] += 1
    total = sum(zone_counts.values())
    result = {}
    for zone, count in zone_counts.items():
        makes = zone_makes[zone]
        result[zone] = {
            "frequency": count / total if total > 0 else 0,
            "fg_pct": makes / count if count > 0 else 0,
            "fga": count,
            "fgm": makes,
        }
    return result


def compute_play_type_profile(synergy_data: list[dict]) -> dict:
    """Extract play-type frequency and efficiency from Synergy data."""
    result = {}
    for row in synergy_data:
        play_type = row.get("PLAY_TYPE") or row.get("play_type", "Unknown")
        result[play_type] = {
            "poss_pct": float(row.get("POSS_PCT", 0)),
            "ppp": float(row.get("PPP", 0)),
            "efg_pct": float(row.get("EFG_PCT", 0)),
            "poss": int(row.get("POSS", 0)),
        }
    return result


def compute_shannon_entropy(distribution: dict[str, float]) -> float:
    """Compute Shannon entropy of a probability distribution in bits."""
    entropy = 0.0
    for p in distribution.values():
        if p > 0:
            entropy -= p * math.log2(p)
    return entropy


def compute_ato_tendencies(pbp: list[dict], team_tricode: str) -> list[dict]:
    """Find possessions immediately after timeouts for a given team."""
    ato_possessions = []
    for i, event in enumerate(pbp):
        if event.get("actionType") == "timeout":
            for j in range(i + 1, min(i + 10, len(pbp))):
                next_event = pbp[j]
                if (next_event.get("teamTricode") == team_tricode
                        and next_event.get("actionType") in ("2pt", "3pt", "freethrow", "turnover")):
                    ato_possessions.append({
                        "period": next_event.get("period"),
                        "clock": next_event.get("clock"),
                        "action_type": next_event.get("actionType"),
                        "description": next_event.get("description", ""),
                        "shot_result": next_event.get("shotResult", ""),
                        "player": next_event.get("playerName", ""),
                    })
                    break
    return ato_possessions


def compute_quarter_opener_tendencies(pbp: list[dict], team_tricode: str) -> list[dict]:
    """Find the first offensive action of each quarter for a team."""
    openers = []
    seen_periods = set()
    for event in pbp:
        period = event.get("period", 0)
        if period in seen_periods:
            continue
        if (event.get("teamTricode") == team_tricode
                and event.get("actionType") in ("2pt", "3pt", "turnover")):
            openers.append({
                "period": period,
                "action_type": event.get("actionType"),
                "description": event.get("description", ""),
                "shot_result": event.get("shotResult", ""),
                "player": event.get("playerName", ""),
            })
            seen_periods.add(period)
    return openers


def build_opponent_playbook(synergy_data, shot_chart, play_by_play, team_tricode) -> dict:
    """Build a complete opponent playbook profile."""
    play_types = compute_play_type_profile(synergy_data)
    pt_distribution = {k: v["poss_pct"] for k, v in play_types.items() if v["poss_pct"] > 0}
    total = sum(pt_distribution.values())
    if total > 0:
        pt_distribution = {k: v / total for k, v in pt_distribution.items()}
    return {
        "team": team_tricode,
        "play_types": play_types,
        "play_type_entropy": compute_shannon_entropy(pt_distribution),
        "shot_zones": compute_shot_zone_distribution(shot_chart),
        "ato_tendencies": compute_ato_tendencies(play_by_play, team_tricode),
        "quarter_openers": compute_quarter_opener_tendencies(play_by_play, team_tricode),
    }
