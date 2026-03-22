"""NBA data ingestion layer with caching, rate limiting, and retry logic.

Every API call saves raw JSON to disk and returns from cache on subsequent calls.
"""

import json
import time
import logging
from pathlib import Path

import requests

from utils.constants import API_REQUEST_DELAY_SECONDS, CURRENT_SEASON, DATA_DIR

logger = logging.getLogger(__name__)


class NBADataClient:
    """NBA API client with disk-based caching, rate limiting, and retry."""

    def __init__(self, data_dir: Path = DATA_DIR, delay: float = API_REQUEST_DELAY_SECONDS):
        self.data_dir = Path(data_dir)
        self.delay = delay
        self._last_request_time: float = 0.0

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _rate_limit(self) -> None:
        """Sleep enough time to enforce at least `self.delay` between requests."""
        elapsed = time.monotonic() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.monotonic()

    def _cache_path(self, *parts: str) -> Path:
        return self.data_dir.joinpath(*parts)

    def _read_cache(self, *parts: str):
        """Return parsed JSON from cache file, or None if absent."""
        path = self._cache_path(*parts)
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def _write_cache(self, data, *parts: str) -> None:
        """Serialise *data* to the cache file, creating parent dirs as needed."""
        path = self._cache_path(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, default=str), encoding="utf-8")

    def _fetch_with_retry(self, fetch_fn, retries: int = 3, **kwargs):
        """Call *fetch_fn* with exponential back-off on failure."""
        last_exc = None
        for attempt in range(retries):
            try:
                self._rate_limit()
                return fetch_fn(**kwargs)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                wait = 2 ** attempt
                logger.warning(
                    "Attempt %d/%d failed: %s — retrying in %ds",
                    attempt + 1, retries, exc, wait,
                )
                time.sleep(wait)
        raise RuntimeError(f"All {retries} attempts failed") from last_exc

    # ------------------------------------------------------------------
    # Play-by-play
    # ------------------------------------------------------------------

    def get_play_by_play(self, game_id: str):
        """Return play-by-play actions list for *game_id*, using cache."""
        cached = self._read_cache("games", game_id, "play_by_play.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(self._fetch_play_by_play, game_id=game_id)
        self._write_cache(data, "games", game_id, "play_by_play.json")
        return data

    def _fetch_play_by_play(self, game_id: str):
        from nba_api.stats.endpoints import playbyplayv3
        ep = playbyplayv3.PlayByPlayV3(game_id=game_id)
        result = ep.get_dict()
        return result["game"]["actions"]

    # ------------------------------------------------------------------
    # Box score
    # ------------------------------------------------------------------

    def get_box_score(self, game_id: str):
        """Return advanced box score dict for *game_id*, using cache."""
        cached = self._read_cache("games", game_id, "box_score.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(self._fetch_box_score, game_id=game_id)
        self._write_cache(data, "games", game_id, "box_score.json")
        return data

    def _fetch_box_score(self, game_id: str):
        from nba_api.stats.endpoints import boxscoreadvancedv2
        ep = boxscoreadvancedv2.BoxScoreAdvancedV2(game_id=game_id)
        return ep.get_normalized_dict()

    # ------------------------------------------------------------------
    # Shot chart
    # ------------------------------------------------------------------

    def get_shot_chart(self, game_id: str, team_id: int = 0):
        """Return list of shot dicts for *game_id*, using cache."""
        cached = self._read_cache("games", game_id, "shot_chart.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(
            self._fetch_shot_chart, game_id=game_id, team_id=team_id
        )
        self._write_cache(data, "games", game_id, "shot_chart.json")
        return data

    def _fetch_shot_chart(self, game_id: str, team_id: int = 0):
        from nba_api.stats.endpoints import shotchartdetail
        ep = shotchartdetail.ShotChartDetail(
            team_id=team_id,
            player_id=0,
            game_id_nullable=game_id,
        )
        raw = ep.get_dict()
        # raw is a legacy resultSets response; find the Shot_Chart_Detail set
        for result_set in raw.get("resultSets", []):
            if result_set.get("name") == "Shot_Chart_Detail":
                headers = result_set["headers"]
                rows = result_set["rowSet"]
                return [dict(zip(headers, row)) for row in rows]
        return []

    # ------------------------------------------------------------------
    # Matchups
    # ------------------------------------------------------------------

    def get_matchups(self, game_id: str):
        """Return matchup rows for *game_id*, using cache."""
        cached = self._read_cache("games", game_id, "matchups.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(self._fetch_matchups, game_id=game_id)
        self._write_cache(data, "games", game_id, "matchups.json")
        return data

    def _fetch_matchups(self, game_id: str):
        from nba_api.stats.endpoints import leagueseasonmatchups
        ep = leagueseasonmatchups.LeagueSeasonMatchups()
        return ep.get_normalized_dict()

    # ------------------------------------------------------------------
    # Rotation
    # ------------------------------------------------------------------

    def get_rotation(self, game_id: str):
        """Return rotation data for *game_id*, using cache."""
        cached = self._read_cache("games", game_id, "rotation.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(self._fetch_rotation, game_id=game_id)
        self._write_cache(data, "games", game_id, "rotation.json")
        return data

    def _fetch_rotation(self, game_id: str):
        from nba_api.stats.endpoints import gamerotation
        ep = gamerotation.GameRotation(game_id=game_id)
        return ep.get_normalized_dict()

    # ------------------------------------------------------------------
    # Synergy play types
    # ------------------------------------------------------------------

    def get_synergy_play_types(self, team_id: int, season: str = None):
        """Return synergy play type rows for *team_id*, using cache."""
        season = season or CURRENT_SEASON
        cached = self._read_cache("teams", str(team_id), season, "synergy.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(
            self._fetch_synergy, team_id=team_id, season=season
        )
        self._write_cache(data, "teams", str(team_id), season, "synergy.json")
        return data

    def _fetch_synergy(self, team_id: int, season: str):
        from nba_api.stats.endpoints import synergyplaytypes
        ep = synergyplaytypes.SynergyPlayTypes(season=season)
        raw = ep.get_dict()
        # Filter by team_id and convert rowSet to dicts
        for result_set in raw.get("resultSets", []):
            if result_set.get("name") == "SynergyPlayType":
                headers = result_set["headers"]
                rows = result_set["rowSet"]
                all_rows = [dict(zip(headers, row)) for row in rows]
                return [r for r in all_rows if r.get("TEAM_ID") == team_id]
        return []

    # ------------------------------------------------------------------
    # Team game log
    # ------------------------------------------------------------------

    def get_team_game_log(self, team_id: int, season: str = None):
        """Return game log rows for *team_id*, using cache."""
        season = season or CURRENT_SEASON
        cached = self._read_cache("teams", str(team_id), season, "game_log.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(
            self._fetch_team_game_log, team_id=team_id, season=season
        )
        self._write_cache(data, "teams", str(team_id), season, "game_log.json")
        return data

    def _fetch_team_game_log(self, team_id: int, season: str):
        from nba_api.stats.endpoints import leaguegamefinder
        ep = leaguegamefinder.LeagueGameFinder(
            team_id_nullable=team_id,
            season_nullable=season,
        )
        raw = ep.get_dict()
        for result_set in raw.get("resultSets", []):
            if result_set.get("name") == "LeagueGameFinderResults":
                headers = result_set["headers"]
                rows = result_set["rowSet"]
                return [dict(zip(headers, row)) for row in rows]
        return []

    # ------------------------------------------------------------------
    # Schedule
    # ------------------------------------------------------------------

    def get_schedule(self, season: str = None):
        """Return the full NBA schedule from cdn.nba.com, using cache."""
        season = season or CURRENT_SEASON
        cached = self._read_cache("schedules", f"{season}.json")
        if cached is not None:
            return cached
        data = self._fetch_with_retry(self._fetch_schedule, season=season)
        self._write_cache(data, "schedules", f"{season}.json")
        return data

    def _fetch_schedule(self, season: str):
        # cdn.nba.com uses season in format "2025-26" → "2025"
        season_year = season.split("-")[0]
        url = (
            f"https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_{season_year}.json"
        )
        self._rate_limit()
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        return resp.json()
