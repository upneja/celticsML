"""Format computed analysis into report-ready structures."""

from collections import Counter
from typing import Any


def format_pregame_context(opponent_playbook: dict, celtics_recent: dict | None = None) -> str:
    """Format analysis data into structured prompt context for Claude."""
    sections = []

    play_types = opponent_playbook.get("play_types", {})
    if play_types:
        lines = [f"## Opponent Play-Type Profile ({opponent_playbook.get('team', 'OPP')})"]
        lines.append(f"Play-type entropy: {opponent_playbook.get('play_type_entropy', 0):.2f} bits")
        for pt, stats in sorted(play_types.items(), key=lambda x: x[1].get("poss_pct", 0), reverse=True):
            if stats.get("poss_pct", 0) > 0.02:
                lines.append(f"- {pt}: {stats['poss_pct']:.1%} of possessions, {stats['ppp']:.2f} PPP, {stats['efg_pct']:.1%} eFG%")
        sections.append("\n".join(lines))

    zones = opponent_playbook.get("shot_zones", {})
    if zones:
        lines = ["## Shot Zone Distribution"]
        for zone, stats in sorted(zones.items(), key=lambda x: x[1].get("frequency", 0), reverse=True):
            if stats.get("frequency", 0) > 0.02:
                lines.append(f"- {zone}: {stats['frequency']:.1%} of shots, {stats['fg_pct']:.1%} FG% ({stats['fgm']}/{stats['fga']})")
        sections.append("\n".join(lines))

    ato = opponent_playbook.get("ato_tendencies", [])
    if ato:
        lines = ["## After-Timeout Tendencies"]
        lines.append(f"Total ATO possessions analyzed: {len(ato)}")
        made = sum(1 for a in ato if a.get("shot_result") == "Made")
        if ato:
            lines.append(f"ATO scoring rate: {made}/{len(ato)} ({made/len(ato):.1%})")
        player_counts = Counter(a.get("player", "") for a in ato if a.get("player"))
        for player, count in player_counts.most_common(3):
            lines.append(f"- {player}: {count} ATO possessions ({count/len(ato):.0%})")
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
