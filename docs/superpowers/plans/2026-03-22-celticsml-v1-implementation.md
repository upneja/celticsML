# CelticsML V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an automated basketball analytics pipeline that generates pre-game tactical predictions and post-game graded analysis for every Celtics game, published to a static site and Twitter.

**Architecture:** Python scripts pull data from nba_api/pbpstats, compute novel metrics (clutch entropy, strategy shifts, ATO analysis), generate reports via Claude API, and output to an Astro static site. No database — JSON on disk. CLI scripts trigger pre-game and post-game analysis.

**Tech Stack:** Python 3.11+, nba_api, pbpstats, anthropic SDK, pandas, scipy, ruptures, plotly, Astro (static site), Whisper (Phase 4)

**Spec:** `docs/superpowers/specs/2026-03-22-celticsml-v1-design.md`

---

## File Structure

```
celticsML/
  src/
    __init__.py
    data/
      __init__.py
      ingest.py          # NBA API wrapper with caching + rate limiting
      schedule.py         # Get upcoming games, opponent info, ref assignments
    analysis/
      __init__.py
      playbook.py         # Opponent playbook builder (shot zones, play types, matchups)
      shifts.py           # Strategy shift detector (rolling z-scores, changepoint detection)
      predictions.py      # Pre-game prediction generator
      grader.py           # Post-game prediction grader with calibration tracking
      metrics.py          # Novel metrics (clutch entropy, ATO, quarter openers)
      matchups.py         # Defender-vs-attacker analysis
    output/
      __init__.py
      reports.py          # Claude API report generation
      formatter.py        # Format analysis JSON into report-ready structures
    utils/
      __init__.py
      bayes.py            # Empirical Bayes shrinkage (beta-binomial)
      garbage_time.py     # Garbage time filter (CTG-style)
      possession.py       # Heuristic play-type classifier for PBP data
      constants.py        # Team IDs, play type mappings, NBA config
  tests/
    __init__.py
    test_constants.py
    test_ingest.py
    test_playbook.py
    test_bayes.py
    test_garbage_time.py
    test_possession.py
    test_metrics.py
    test_shifts.py
    test_predictions.py
    test_grader.py
    test_reports.py
  scripts/
    pregame.py            # CLI: generate pre-game report for next Celtics game
    postgame.py           # CLI: generate post-game report for latest Celtics game
    backfill.py           # CLI: initial data population
    weekly.py             # CLI: generate weekly leaderboards
  site/                   # Astro static site (Phase 1 minimal, Phase 4 polish)
  data/                   # Cached API data (gitignored)
  output/                 # Generated reports (gitignored)
  logs/                   # Run logs (gitignored)
  requirements.txt
  .gitignore
  pyproject.toml
```

---

## Phase 1: Data Pipeline + First Report

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `src/__init__.py`, `src/data/__init__.py`, `src/analysis/__init__.py`, `src/output/__init__.py`, `src/utils/__init__.py`, `tests/__init__.py`
- Create: `src/utils/constants.py`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "celticsml"
version = "0.1.0"
description = "Automated basketball analytics for the Boston Celtics"
requires-python = ">=3.11"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

- [ ] **Step 2: Create requirements.txt**

```
nba_api>=1.4
pbpstats>=0.1
anthropic>=0.40
pandas>=2.0
scipy>=1.11
ruptures>=1.1
plotly>=5.18
requests>=2.31
```

- [ ] **Step 3: Create .gitignore**

```
data/
output/
logs/
__pycache__/
*.pyc
.env
.venv/
node_modules/
site/dist/
```

- [ ] **Step 4: Create all __init__.py files (empty)**

- [ ] **Step 5: Create src/utils/constants.py**

```python
"""NBA constants: team IDs, play type mappings, configuration."""

# Boston Celtics
CELTICS_TEAM_ID = 1610612738
CELTICS_ABBREVIATION = "BOS"

# Current season
CURRENT_SEASON = "2025-26"
CURRENT_SEASON_TYPE = "Regular Season"

# All 30 team IDs (abbreviation -> ID)
TEAM_IDS = {
    "ATL": 1610612737, "BOS": 1610612738, "BKN": 1610612751,
    "CHA": 1610612766, "CHI": 1610612741, "CLE": 1610612739,
    "DAL": 1610612742, "DEN": 1610612743, "DET": 1610612765,
    "GSW": 1610612744, "HOU": 1610612745, "IND": 1610612754,
    "LAC": 1610612746, "LAL": 1610612747, "MEM": 1610612763,
    "MIA": 1610612748, "MIL": 1610612749, "MIN": 1610612750,
    "NOP": 1610612740, "NYK": 1610612752, "OKC": 1610612760,
    "ORL": 1610612753, "PHI": 1610612755, "PHX": 1610612756,
    "POR": 1610612757, "SAC": 1610612758, "SAS": 1610612759,
    "TOR": 1610612761, "UTA": 1610612762, "WAS": 1610612764,
}

TEAM_ID_TO_ABBREV = {v: k for k, v in TEAM_IDS.items()}

# Synergy play types (11 total)
SYNERGY_PLAY_TYPES = [
    "Isolation", "Transition", "PRBallHandler", "PRRollman",
    "Postup", "Spotup", "Handoff", "Cut", "OffScreen",
    "OffRebound", "Misc",
]

# Our heuristic play-type taxonomy (6 classifiable types)
PLAY_TYPE_TAXONOMY = [
    "Transition", "Isolation", "Post-up", "Spot-up", "Cut/Putback", "Other",
]

# Shot zones from ShotChartDetail
SHOT_ZONES = [
    "Restricted Area", "In The Paint (Non-RA)", "Mid-Range",
    "Left Corner 3", "Right Corner 3", "Above the Break 3",
    "Backcourt",
]

# Clutch time definition
CLUTCH_PERIOD_MIN = 4  # Q4 or later
CLUTCH_TIME_REMAINING_SEC = 300  # 5 minutes
CLUTCH_SCORE_MARGIN = 5  # within 5 points

# Garbage time thresholds (Cleaning the Glass style)
# (min_remaining_seconds, margin_threshold)
GARBAGE_TIME_THRESHOLDS = [
    (540, 25),  # 12-9 min: margin >= 25
    (360, 20),  # 9-6 min: margin >= 20
    (0, 10),    # 6-0 min: margin >= 10
]
GARBAGE_TIME_MAX_STARTERS = 2  # max combined starters on court

# Empirical Bayes priors (published NBA stabilization rates)
BAYES_PRIORS = {
    "3P%": {"alpha": 73.2, "beta": 137.3},
    "2P%": {"alpha": 54.9, "beta": 60.7},
    "FT%": {"alpha": 15.5, "beta": 5.5},
}

# Prediction confidence thresholds
CONFIDENCE_LEVELS = {
    "high": {"min_possessions": 100, "min_sigma": 1.5},
    "medium": {"min_possessions": 50, "min_sigma": 1.0},
    "low": {"min_possessions": 30, "min_sigma": 0.5},
}

# API rate limiting
API_REQUEST_DELAY_SECONDS = 1.5  # seconds between nba_api requests

# Data directories
import pathlib
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
LOGS_DIR = PROJECT_ROOT / "logs"
```

- [ ] **Step 6: Install dependencies and verify**

Run: `cd /Users/upneja/Projects/celticsML && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
Expected: All packages install successfully.

- [ ] **Step 7: Write and run basic test**

Create `tests/test_constants.py`:
```python
from utils.constants import CELTICS_TEAM_ID, TEAM_IDS, TEAM_ID_TO_ABBREV

def test_celtics_team_id():
    assert CELTICS_TEAM_ID == 1610612738

def test_team_ids_count():
    assert len(TEAM_IDS) == 30

def test_reverse_lookup():
    assert TEAM_ID_TO_ABBREV[1610612738] == "BOS"
```

Run: `cd /Users/upneja/Projects/celticsML && python -m pytest tests/test_constants.py -v`
Expected: 3 tests PASS.

- [ ] **Step 8: Commit**

```bash
git add -A && git commit -m "feat: project scaffolding with constants, deps, and gitignore"
```

---

### Task 2: Data Ingestion Layer

**Files:**
- Create: `src/data/ingest.py`
- Create: `tests/test_ingest.py`

This module wraps nba_api with caching, rate limiting, and retry logic. Every API call saves raw JSON to disk and returns from cache on subsequent calls.

- [ ] **Step 1: Write failing tests for the cache layer**

Create `tests/test_ingest.py`:
```python
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
from data.ingest import NBADataClient

def test_cache_hit_returns_cached_data(tmp_path):
    """When cached data exists, don't call the API."""
    client = NBADataClient(data_dir=tmp_path)
    cache_path = tmp_path / "games" / "0022500001" / "box_score.json"
    cache_path.parent.mkdir(parents=True)
    cache_path.write_text(json.dumps({"cached": True}))

    result = client.get_box_score("0022500001")
    assert result == {"cached": True}

def test_cache_miss_calls_api(tmp_path):
    """When no cache exists, call the API and save result."""
    client = NBADataClient(data_dir=tmp_path)

    mock_data = {"GAME_ID": "0022500001", "stats": [1, 2, 3]}
    with patch.object(client, "_fetch_box_score", return_value=mock_data):
        result = client.get_box_score("0022500001")

    assert result == mock_data
    cache_path = tmp_path / "games" / "0022500001" / "box_score.json"
    assert cache_path.exists()
    assert json.loads(cache_path.read_text()) == mock_data

def test_get_shot_chart_returns_dataframe_shape(tmp_path):
    """Shot chart should return list of shot dicts with required keys."""
    client = NBADataClient(data_dir=tmp_path)
    mock_shots = [
        {"LOC_X": 10, "LOC_Y": 20, "SHOT_ZONE_BASIC": "Mid-Range",
         "SHOT_MADE_FLAG": 1, "SHOT_TYPE": "2PT Field Goal"}
    ]
    with patch.object(client, "_fetch_shot_chart", return_value=mock_shots):
        result = client.get_shot_chart("0022500001")

    assert len(result) == 1
    assert "LOC_X" in result[0]
    assert "SHOT_ZONE_BASIC" in result[0]
```

Run: `python -m pytest tests/test_ingest.py -v`
Expected: FAIL (module not found).

- [ ] **Step 2: Implement NBADataClient**

Create `src/data/ingest.py`:
```python
"""NBA data ingestion with caching, rate limiting, and retry logic."""

import json
import logging
import time
from pathlib import Path
from typing import Any

from nba_api.stats.endpoints import (
    boxscoreadvancedv2,
    boxscoresummaryv2,
    gamerotation,
    leaguedashlineups,
    leaguedashptdefend,
    leaguedashptstats,
    leaguegamefinder,
    leaguehustlestatsplayer,
    leagueseasonmatchups,
    playbyplayv3,
    shotchartdetail,
    synergyplaytypes,
)
from nba_api.stats.static import teams as nba_teams

from utils.constants import (
    API_REQUEST_DELAY_SECONDS,
    CURRENT_SEASON,
    DATA_DIR,
)

logger = logging.getLogger(__name__)


class NBADataClient:
    """Cached, rate-limited wrapper around nba_api endpoints."""

    def __init__(self, data_dir: Path | None = None, delay: float = API_REQUEST_DELAY_SECONDS):
        self.data_dir = data_dir or DATA_DIR
        self.delay = delay
        self._last_request_time = 0.0

    def _rate_limit(self):
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.time()

    def _cache_path(self, *parts: str) -> Path:
        return self.data_dir.joinpath(*parts)

    def _read_cache(self, *parts: str) -> Any | None:
        path = self._cache_path(*parts)
        if path.exists():
            logger.debug(f"Cache hit: {path}")
            return json.loads(path.read_text())
        return None

    def _write_cache(self, data: Any, *parts: str) -> None:
        path = self._cache_path(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, default=str))
        logger.debug(f"Cached: {path}")

    def _fetch_with_retry(self, fetch_fn, retries: int = 3, **kwargs) -> Any:
        for attempt in range(retries):
            try:
                self._rate_limit()
                return fetch_fn(**kwargs)
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1}/{retries} failed: {e}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                else:
                    raise

    # --- Game-level endpoints ---

    def get_play_by_play(self, game_id: str) -> list[dict]:
        cached = self._read_cache("games", game_id, "play_by_play.json")
        if cached is not None:
            return cached
        data = self._fetch_play_by_play(game_id)
        self._write_cache(data, "games", game_id, "play_by_play.json")
        return data

    def _fetch_play_by_play(self, game_id: str) -> list[dict]:
        result = self._fetch_with_retry(
            lambda **kw: playbyplayv3.PlayByPlayV3(**kw).get_dict(),
            game_id=game_id,
        )
        # V3 returns {"game": {"actions": [...]}} not resultSets
        return result["game"]["actions"]

    def get_box_score(self, game_id: str) -> dict:
        cached = self._read_cache("games", game_id, "box_score.json")
        if cached is not None:
            return cached
        data = self._fetch_box_score(game_id)
        self._write_cache(data, "games", game_id, "box_score.json")
        return data

    def _fetch_box_score(self, game_id: str) -> dict:
        result = self._fetch_with_retry(
            lambda **kw: boxscoreadvancedv2.BoxScoreAdvancedV2(**kw).get_dict(),
            game_id=game_id,
        )
        return result["resultSets"]

    def get_shot_chart(self, game_id: str, team_id: int = 0) -> list[dict]:
        cached = self._read_cache("games", game_id, "shot_chart.json")
        if cached is not None:
            return cached
        data = self._fetch_shot_chart(game_id, team_id)
        self._write_cache(data, "games", game_id, "shot_chart.json")
        return data

    def _fetch_shot_chart(self, game_id: str, team_id: int = 0) -> list[dict]:
        result = self._fetch_with_retry(
            lambda **kw: shotchartdetail.ShotChartDetail(**kw).get_dict(),
            game_id_nullable=game_id,
            team_id=team_id,
            player_id=0,
            context_measure_simple="FGA",
            season_nullable=CURRENT_SEASON,
        )
        # Convert rowSet to list of dicts using headers
        headers = result["resultSets"][0]["headers"]
        rows = result["resultSets"][0]["rowSet"]
        return [dict(zip(headers, row)) for row in rows]

    def get_matchups(self, game_id: str) -> list[dict]:
        cached = self._read_cache("games", game_id, "matchups.json")
        if cached is not None:
            return cached
        data = self._fetch_matchups(game_id)
        self._write_cache(data, "games", game_id, "matchups.json")
        return data

    def _fetch_matchups(self, game_id: str) -> list[dict]:
        result = self._fetch_with_retry(
            lambda **kw: leagueseasonmatchups.LeagueSeasonMatchups(**kw).get_dict(),
            season=CURRENT_SEASON,
        )
        return result["resultSets"][0]["rowSet"]

    def get_rotation(self, game_id: str) -> dict:
        cached = self._read_cache("games", game_id, "rotation.json")
        if cached is not None:
            return cached
        data = self._fetch_rotation(game_id)
        self._write_cache(data, "games", game_id, "rotation.json")
        return data

    def _fetch_rotation(self, game_id: str) -> dict:
        result = self._fetch_with_retry(
            lambda **kw: gamerotation.GameRotation(**kw).get_dict(),
            game_id=game_id,
        )
        return result["resultSets"]

    # --- Team-level endpoints ---

    def get_synergy_play_types(self, team_id: int, season: str | None = None) -> list[dict]:
        season = season or CURRENT_SEASON
        cached = self._read_cache("teams", str(team_id), "synergy_play_types.json")
        if cached is not None:
            return cached
        data = self._fetch_synergy(team_id, season)
        self._write_cache(data, "teams", str(team_id), "synergy_play_types.json")
        return data

    def _fetch_synergy(self, team_id: int, season: str) -> list[dict]:
        result = self._fetch_with_retry(
            lambda **kw: synergyplaytypes.SynergyPlayTypes(**kw).get_dict(),
            season=season,
            play_type_nullable="",
            type_grouping_nullable="offensive",
            per_mode_simple="PerGame",
            player_or_team_abbreviation="T",
        )
        rows = result["resultSets"][0]["rowSet"]
        headers = result["resultSets"][0]["headers"]
        return [dict(zip(headers, row)) for row in rows if row[1] == team_id or str(row[1]) == str(team_id)]

    def get_team_game_log(self, team_id: int, season: str | None = None) -> list[dict]:
        season = season or CURRENT_SEASON
        cached = self._read_cache("teams", str(team_id), "game_log.json")
        if cached is not None:
            return cached
        data = self._fetch_team_game_log(team_id, season)
        self._write_cache(data, "teams", str(team_id), "game_log.json")
        return data

    def _fetch_team_game_log(self, team_id: int, season: str) -> list[dict]:
        result = self._fetch_with_retry(
            lambda **kw: leaguegamefinder.LeagueGameFinder(**kw).get_dict(),
            team_id_nullable=team_id,
            season_nullable=season,
        )
        rows = result["resultSets"][0]["rowSet"]
        headers = result["resultSets"][0]["headers"]
        return [dict(zip(headers, row)) for row in rows]

    # --- Schedule ---

    def get_schedule(self) -> dict:
        """Fetch current season schedule from CDN."""
        import requests
        cached = self._read_cache("schedule", "2025-26_schedule.json")
        if cached is not None:
            return cached
        url = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        self._write_cache(data, "schedule", "2025-26_schedule.json")
        return data
```

- [ ] **Step 3: Run tests to verify they pass**

Run: `python -m pytest tests/test_ingest.py -v`
Expected: 3 tests PASS.

- [ ] **Step 4: Commit**

```bash
git add src/data/ingest.py tests/test_ingest.py && git commit -m "feat: NBA data ingestion layer with caching and rate limiting"
```

---

### Task 3: Schedule Module

**Files:**
- Create: `src/data/schedule.py`

- [ ] **Step 1: Implement schedule module**

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add src/data/schedule.py && git commit -m "feat: schedule module for finding upcoming Celtics games"
```

---

### Task 4: Utility Modules (Bayes, Garbage Time, Possession Classifier)

**Files:**
- Create: `src/utils/bayes.py`
- Create: `src/utils/garbage_time.py`
- Create: `src/utils/possession.py`
- Create: `tests/test_bayes.py`
- Create: `tests/test_garbage_time.py`
- Create: `tests/test_possession.py`

- [ ] **Step 1: Write failing tests for Empirical Bayes**

```python
# tests/test_bayes.py
from utils.bayes import shrink_rate

def test_shrink_rate_small_sample_pulls_toward_prior():
    """With 2 makes in 5 attempts, estimate should be pulled toward prior mean."""
    # 3P% prior: alpha=73.2, beta=137.3 -> prior mean = 0.348
    result = shrink_rate(makes=2, attempts=5, alpha=73.2, beta=137.3)
    assert 0.34 < result < 0.40  # raw is 0.40, should shrink toward 0.348

def test_shrink_rate_large_sample_stays_near_observed():
    """With 100 makes in 250 attempts, estimate should stay near 0.40."""
    result = shrink_rate(makes=100, attempts=250, alpha=73.2, beta=137.3)
    assert 0.38 < result < 0.42  # raw is 0.40, large sample dominates

def test_shrink_rate_zero_attempts_returns_prior_mean():
    result = shrink_rate(makes=0, attempts=0, alpha=73.2, beta=137.3)
    assert abs(result - 73.2 / (73.2 + 137.3)) < 0.001
```

- [ ] **Step 2: Implement Empirical Bayes**

```python
# src/utils/bayes.py
"""Empirical Bayes shrinkage for small-sample basketball statistics."""

from utils.constants import BAYES_PRIORS


def shrink_rate(makes: int, attempts: int, alpha: float, beta: float) -> float:
    """Beta-binomial shrinkage estimate.

    Returns (makes + alpha) / (attempts + alpha + beta).
    With zero attempts, returns the prior mean alpha / (alpha + beta).
    """
    return (makes + alpha) / (attempts + alpha + beta)


def shrink_3pt(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["3P%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])


def shrink_2pt(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["2P%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])


def shrink_ft(makes: int, attempts: int) -> float:
    p = BAYES_PRIORS["FT%"]
    return shrink_rate(makes, attempts, p["alpha"], p["beta"])
```

- [ ] **Step 3: Run Bayes tests**

Run: `python -m pytest tests/test_bayes.py -v`
Expected: 3 PASS.

- [ ] **Step 4: Write failing tests for garbage time filter**

```python
# tests/test_garbage_time.py
from utils.garbage_time import is_garbage_time

def test_blowout_q4_is_garbage_time():
    """Q4, 10 min left, up by 30, 1 starter on court -> garbage time."""
    assert is_garbage_time(period=4, seconds_remaining=600, margin=30, combined_starters=1)

def test_close_game_q4_not_garbage_time():
    """Q4, 3 min left, up by 5 -> not garbage time."""
    assert not is_garbage_time(period=4, seconds_remaining=180, margin=5, combined_starters=4)

def test_q3_never_garbage_time():
    """Q3 is never garbage time regardless of margin."""
    assert not is_garbage_time(period=3, seconds_remaining=300, margin=40, combined_starters=0)

def test_margin_threshold_boundary():
    """Q4, 8 min left (480s), margin must be >= 20. Test boundary."""
    assert is_garbage_time(period=4, seconds_remaining=480, margin=20, combined_starters=1)
    assert not is_garbage_time(period=4, seconds_remaining=480, margin=19, combined_starters=1)

def test_too_many_starters_not_garbage():
    """Even with big margin, 3+ starters means not garbage time."""
    assert not is_garbage_time(period=4, seconds_remaining=300, margin=30, combined_starters=3)
```

- [ ] **Step 5: Implement garbage time filter**

```python
# src/utils/garbage_time.py
"""Garbage time filter replicating Cleaning the Glass methodology."""

from utils.constants import GARBAGE_TIME_THRESHOLDS, GARBAGE_TIME_MAX_STARTERS


def is_garbage_time(
    period: int,
    seconds_remaining: float,
    margin: int,
    combined_starters: int,
) -> bool:
    """Determine if a game moment is garbage time.

    Args:
        period: Game period (4 = Q4, 5+ = OT).
        seconds_remaining: Seconds left in the period.
        margin: Absolute score margin (always positive).
        combined_starters: Total starters from both teams currently on court.

    Returns:
        True if this moment qualifies as garbage time.
    """
    # Only Q4 or later
    if period < 4:
        return False

    # Must have few starters on court
    if combined_starters > GARBAGE_TIME_MAX_STARTERS:
        return False

    # Check margin thresholds by time remaining
    # GARBAGE_TIME_THRESHOLDS = [(540, 25), (360, 20), (0, 10)]
    for min_seconds, min_margin in GARBAGE_TIME_THRESHOLDS:
        if seconds_remaining >= min_seconds:
            return margin >= min_margin

    # Under 0 seconds remaining (shouldn't happen but defensive)
    return margin >= GARBAGE_TIME_THRESHOLDS[-1][1]
```

- [ ] **Step 6: Run garbage time tests**

Run: `python -m pytest tests/test_garbage_time.py -v`
Expected: 5 PASS.

- [ ] **Step 7: Write failing tests for possession classifier**

```python
# tests/test_possession.py
from utils.possession import classify_play_type

def test_transition_short_possession():
    """Short possession after live-ball turnover -> Transition."""
    result = classify_play_type(
        possession_seconds=4.0,
        start_type="LiveBallTurnover",
        action_description="Driving Layup Shot",
        has_assist=True,
        is_offensive_rebound=False,
    )
    assert result == "Transition"

def test_postup_from_description():
    """Action description with 'Hook Shot' from close range -> Post-up."""
    result = classify_play_type(
        possession_seconds=12.0,
        start_type="FieldGoalMade",
        action_description="Turnaround Hook Shot",
        has_assist=False,
        is_offensive_rebound=False,
    )
    assert result == "Post-up"

def test_putback_after_oreb():
    """Shot immediately after offensive rebound -> Cut/Putback."""
    result = classify_play_type(
        possession_seconds=3.0,
        start_type="OffensiveRebound",
        action_description="Putback Layup Shot",
        has_assist=False,
        is_offensive_rebound=True,
    )
    assert result == "Cut/Putback"

def test_isolation_long_possession_no_assist():
    """Long possession, no assist, not transition -> Isolation."""
    result = classify_play_type(
        possession_seconds=15.0,
        start_type="FieldGoalMade",
        action_description="Step Back Jump Shot",
        has_assist=False,
        is_offensive_rebound=False,
    )
    assert result == "Isolation"

def test_spotup_catch_and_shoot_with_assist():
    """Catch-and-shoot with assist -> Spot-up."""
    result = classify_play_type(
        possession_seconds=10.0,
        start_type="FieldGoalMade",
        action_description="3PT Jump Shot",
        has_assist=True,
        is_offensive_rebound=False,
    )
    assert result == "Spot-up"

def test_unclassifiable_returns_other():
    """Ambiguous possession -> Other."""
    result = classify_play_type(
        possession_seconds=10.0,
        start_type="FieldGoalMade",
        action_description="Driving Floating Jump Shot",
        has_assist=True,
        is_offensive_rebound=False,
    )
    # Driving + assist could be PnR or handoff — unclassifiable
    assert result == "Other"
```

- [ ] **Step 8: Implement possession classifier**

```python
# src/utils/possession.py
"""Heuristic play-type classifier for PBP possessions.

Classifies into 6 types: Transition, Isolation, Post-up, Spot-up, Cut/Putback, Other.
See spec for classification logic and expected ~60-70% coverage.
"""

import re

# Action descriptions indicating post-up plays
POSTUP_PATTERNS = re.compile(
    r"(hook shot|fadeaway|post up|turnaround|back down)",
    re.IGNORECASE,
)

# Action descriptions indicating cuts or putbacks
CUT_PATTERNS = re.compile(
    r"(cutting|alley oop|putback|tip shot|dunk shot.*assist)",
    re.IGNORECASE,
)

# Action descriptions indicating driving (ambiguous — could be PnR, ISO, etc.)
DRIVING_PATTERNS = re.compile(
    r"(driving|floating|finger roll|running)",
    re.IGNORECASE,
)

TRANSITION_MAX_SECONDS = 8.0
TRANSITION_START_TYPES = {"LiveBallTurnover", "OffLiveFreeThrow", "FieldGoalMissed"}


def classify_play_type(
    possession_seconds: float,
    start_type: str,
    action_description: str,
    has_assist: bool,
    is_offensive_rebound: bool,
) -> str:
    """Classify a possession into one of 6 play types.

    Args:
        possession_seconds: Duration of the possession in seconds.
        start_type: How this possession started (from pbpstats).
        action_description: The shot/turnover description from PBP.
        has_assist: Whether the scoring play had an assist.
        is_offensive_rebound: Whether this came off an offensive rebound.

    Returns:
        One of: "Transition", "Isolation", "Post-up", "Spot-up", "Cut/Putback", "Other"
    """
    desc = action_description or ""

    # 1. Transition: short possession after live-ball event
    if possession_seconds <= TRANSITION_MAX_SECONDS and start_type in TRANSITION_START_TYPES:
        return "Transition"

    # 2. Cut/Putback: offensive rebound or cutting action
    if is_offensive_rebound:
        return "Cut/Putback"
    if CUT_PATTERNS.search(desc):
        return "Cut/Putback"

    # 3. Post-up: action description indicates post play
    if POSTUP_PATTERNS.search(desc):
        return "Post-up"

    # 4. Driving plays are ambiguous (could be PnR, ISO, handoff)
    if DRIVING_PATTERNS.search(desc):
        if not has_assist:
            return "Isolation"  # driving without assist is likely ISO
        return "Other"  # driving with assist could be PnR/handoff

    # 5. Spot-up: catch-and-shoot with assist, non-transition
    if has_assist and possession_seconds > TRANSITION_MAX_SECONDS:
        return "Spot-up"

    # 6. Isolation: long possession, no assist, halfcourt
    if not has_assist and possession_seconds > 7.0:
        return "Isolation"

    return "Other"
```

- [ ] **Step 9: Run possession classifier tests**

Run: `python -m pytest tests/test_possession.py -v`
Expected: 6 PASS.

- [ ] **Step 10: Commit**

```bash
git add src/utils/ tests/test_bayes.py tests/test_garbage_time.py tests/test_possession.py && git commit -m "feat: utility modules — Bayes shrinkage, garbage time filter, possession classifier"
```

---

### Task 5: Opponent Playbook Builder

**Files:**
- Create: `src/analysis/playbook.py`
- Create: `tests/test_playbook.py`

The core analysis module. Takes raw data and computes the structured metrics that feed into reports.

- [ ] **Step 1: Write failing tests**

```python
# tests/test_playbook.py
from analysis.playbook import (
    compute_shot_zone_distribution,
    compute_play_type_profile,
    compute_ato_tendencies,
    compute_quarter_opener_tendencies,
    build_opponent_playbook,
)

def test_shot_zone_distribution_sums_to_one():
    shots = [
        {"SHOT_ZONE_BASIC": "Restricted Area", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Restricted Area", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Above the Break 3", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Above the Break 3", "SHOT_MADE_FLAG": 1},
    ]
    dist = compute_shot_zone_distribution(shots)
    total = sum(dist[zone]["frequency"] for zone in dist)
    assert abs(total - 1.0) < 0.001

def test_shot_zone_distribution_accuracy():
    shots = [
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 0},
        {"SHOT_ZONE_BASIC": "Mid-Range", "SHOT_MADE_FLAG": 1},
    ]
    dist = compute_shot_zone_distribution(shots)
    assert dist["Mid-Range"]["frequency"] == 1.0
    assert abs(dist["Mid-Range"]["fg_pct"] - 0.667) < 0.01

def test_ato_tendencies_identifies_post_timeout():
    """ATO analysis should find possessions after timeout events."""
    pbp = [
        {"actionType": "timeout", "period": 4, "clock": "PT05M00.00S", "teamTricode": "NYK",
         "description": "Full Timeout", "shotResult": "", "personId": 0},
        {"actionType": "2pt", "period": 4, "clock": "PT04M45.00S", "teamTricode": "NYK",
         "description": "Driving Layup Shot", "shotResult": "Made", "personId": 12345,
         "playerName": "Brunson"},
    ]
    result = compute_ato_tendencies(pbp, "NYK")
    assert len(result) >= 1
    assert result[0]["shot_result"] == "Made"
```

- [ ] **Step 2: Implement playbook builder**

```python
# src/analysis/playbook.py
"""Opponent playbook builder — computes tactical profiles from raw data."""

import math
from collections import Counter, defaultdict
from typing import Any


def compute_shot_zone_distribution(shots: list[dict]) -> dict:
    """Compute shot frequency and FG% by zone.

    Returns dict of zone -> {frequency, fg_pct, fga, fgm}.
    """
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
    """Extract play-type frequency and efficiency from Synergy data.

    Returns dict of play_type -> {poss_pct, ppp, efg_pct, poss}.
    """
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
    """Compute Shannon entropy of a probability distribution.

    Args:
        distribution: dict of category -> probability (must sum to ~1.0)

    Returns:
        Entropy in bits.
    """
    entropy = 0.0
    for p in distribution.values():
        if p > 0:
            entropy -= p * math.log2(p)
    return entropy


def compute_ato_tendencies(pbp: list[dict], team_tricode: str) -> list[dict]:
    """Find possessions immediately after timeouts for a given team.

    Returns list of ATO possession summaries.
    """
    ato_possessions = []
    for i, event in enumerate(pbp):
        if event.get("actionType") == "timeout":
            # Find the next scoring/shot event for the team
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
    """Find the first offensive action of each quarter for a team.

    Returns list of quarter-opener summaries.
    """
    openers = []
    current_period = 0

    for event in pbp:
        period = event.get("period", 0)
        if period != current_period:
            current_period = period
            # Find first shot/turnover for this team in this period
            found = False
        else:
            continue

        # Scan forward for first action
        period_events = [e for e in pbp if e.get("period") == period]
        for e in period_events:
            if (e.get("teamTricode") == team_tricode
                    and e.get("actionType") in ("2pt", "3pt", "turnover")):
                openers.append({
                    "period": period,
                    "action_type": e.get("actionType"),
                    "description": e.get("description", ""),
                    "shot_result": e.get("shotResult", ""),
                    "player": e.get("playerName", ""),
                })
                break
    return openers


def build_opponent_playbook(
    synergy_data: list[dict],
    shot_chart: list[dict],
    play_by_play: list[dict],
    team_tricode: str,
) -> dict:
    """Build a complete opponent playbook profile.

    Returns structured dict with all computed metrics.
    """
    play_types = compute_play_type_profile(synergy_data)

    # Compute play-type entropy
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
```

- [ ] **Step 3: Run playbook tests**

Run: `python -m pytest tests/test_playbook.py -v`
Expected: 3 PASS.

- [ ] **Step 4: Commit**

```bash
git add src/analysis/playbook.py tests/test_playbook.py && git commit -m "feat: opponent playbook builder with shot zones, play types, ATO, quarter openers"
```

---

### Task 6: Claude Report Generation

**Files:**
- Create: `src/output/reports.py`
- Create: `src/output/formatter.py`

- [ ] **Step 1: Implement report formatter (no Claude dependency)**

```python
# src/output/formatter.py
"""Format computed analysis into report-ready structures."""

import json
from typing import Any


def format_pregame_context(
    opponent_playbook: dict,
    celtics_recent: dict | None = None,
) -> str:
    """Format analysis data into a structured prompt context for Claude.

    Returns a string of structured facts Claude will synthesize into a report.
    """
    sections = []

    # Opponent play types
    play_types = opponent_playbook.get("play_types", {})
    if play_types:
        lines = [f"## Opponent Play-Type Profile ({opponent_playbook.get('team', 'OPP')})"]
        lines.append(f"Play-type entropy: {opponent_playbook.get('play_type_entropy', 0):.2f} bits")
        for pt, stats in sorted(play_types.items(), key=lambda x: x[1].get("poss_pct", 0), reverse=True):
            if stats.get("poss_pct", 0) > 0.02:
                lines.append(
                    f"- {pt}: {stats['poss_pct']:.1%} of possessions, "
                    f"{stats['ppp']:.2f} PPP, {stats['efg_pct']:.1%} eFG%"
                )
        sections.append("\n".join(lines))

    # Shot zone distribution
    zones = opponent_playbook.get("shot_zones", {})
    if zones:
        lines = [f"## Shot Zone Distribution"]
        for zone, stats in sorted(zones.items(), key=lambda x: x[1].get("frequency", 0), reverse=True):
            if stats.get("frequency", 0) > 0.02:
                lines.append(
                    f"- {zone}: {stats['frequency']:.1%} of shots, "
                    f"{stats['fg_pct']:.1%} FG% ({stats['fgm']}/{stats['fga']})"
                )
        sections.append("\n".join(lines))

    # ATO tendencies
    ato = opponent_playbook.get("ato_tendencies", [])
    if ato:
        lines = ["## After-Timeout Tendencies"]
        lines.append(f"Total ATO possessions analyzed: {len(ato)}")
        made = sum(1 for a in ato if a.get("shot_result") == "Made")
        lines.append(f"ATO scoring rate: {made}/{len(ato)} ({made/len(ato):.1%})" if ato else "")
        # Top players receiving ATO touches
        from collections import Counter
        player_counts = Counter(a.get("player", "") for a in ato if a.get("player"))
        for player, count in player_counts.most_common(3):
            lines.append(f"- {player}: {count} ATO possessions ({count/len(ato):.0%})")
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
```

- [ ] **Step 2: Implement Claude report generator**

```python
# src/output/reports.py
"""Generate natural language reports via Claude API."""

import json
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


def generate_pregame_report(
    formatted_context: str,
    opponent_name: str,
    game_date: str,
) -> str:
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


def generate_postgame_report(
    predictions_json: str,
    actual_game_data: str,
    opponent_name: str,
) -> str:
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
```

- [ ] **Step 3: Commit**

```bash
git add src/output/ && git commit -m "feat: Claude report generation with formatter and tweet extraction"
```

---

### Task 7: Pre-Game CLI Script

**Files:**
- Create: `scripts/pregame.py`

This ties everything together — the first end-to-end pipeline.

- [ ] **Step 1: Implement pregame script**

```python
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

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data.ingest import NBADataClient
from data.schedule import find_next_celtics_game, get_opponent_game_ids
from analysis.playbook import build_opponent_playbook
from output.formatter import format_pregame_context
from output.reports import generate_pregame_report, generate_tweet
from utils.constants import (
    CELTICS_TEAM_ID,
    TEAM_IDS,
    OUTPUT_DIR,
    LOGS_DIR,
    DATA_DIR,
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

    # Find next game or use specified opponent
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

    # Fetch Synergy play types
    logger.info("Fetching Synergy play types...")
    synergy = client.get_synergy_play_types(opponent_id)

    # Fetch shot charts for recent games
    logger.info("Fetching shot charts...")
    all_shots = []
    for gid in recent_game_ids:
        try:
            shots = client.get_shot_chart(gid, team_id=opponent_id)
            all_shots.extend(shots)
        except Exception as e:
            logger.warning(f"Failed to get shot chart for {gid}: {e}")

    # Fetch play-by-play for recent games
    logger.info("Fetching play-by-play...")
    all_pbp = []
    for gid in recent_game_ids:
        try:
            pbp = client.get_play_by_play(gid)
            all_pbp.extend(pbp)
        except Exception as e:
            logger.warning(f"Failed to get PBP for {gid}: {e}")

    # Build playbook
    logger.info("Building opponent playbook...")
    playbook = build_opponent_playbook(
        synergy_data=synergy,
        shot_chart=all_shots,
        play_by_play=all_pbp,
        team_tricode=opponent_abbrev,
    )

    # Save raw analysis
    output_path = OUTPUT_DIR / f"pregame_{opponent_abbrev}_{game_date}.json"
    output_path.write_text(json.dumps(playbook, indent=2, default=str))
    logger.info(f"Raw analysis saved: {output_path}")

    # Generate report
    if not args.no_claude:
        logger.info("Generating report via Claude...")
        context = format_pregame_context(playbook)
        report = generate_pregame_report(context, opponent_abbrev, game_date)

        report_path = OUTPUT_DIR / f"pregame_{opponent_abbrev}_{game_date}.md"
        report_path.write_text(report)
        logger.info(f"Report saved: {report_path}")

        # Generate tweet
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

    # Summary
    endpoints_hit = len(recent_game_ids) * 2 + 2  # shots + pbp per game + synergy + schedule
    logger.info(f"Done. Endpoints hit: ~{endpoints_hit}. Report generated: {not args.no_claude}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Test end-to-end with --no-claude flag**

Run: `cd /Users/upneja/Projects/celticsML && source .venv/bin/activate && python scripts/pregame.py --opponent NYK --no-claude --games 3`
Expected: Fetches data from nba_api, prints raw analysis context. May take 30-60 seconds due to API rate limiting.

- [ ] **Step 3: Test with Claude (requires ANTHROPIC_API_KEY)**

Run: `ANTHROPIC_API_KEY=your-key python scripts/pregame.py --opponent NYK --games 3`
Expected: Prints a full pre-game scouting report + tweet.

- [ ] **Step 4: Commit**

```bash
git add scripts/pregame.py && git commit -m "feat: pre-game CLI script — end-to-end pipeline"
```

---

## Phase 2: Novel Metrics + Prediction Loop

### Task 8: Novel Metrics Module

**Files:**
- Create: `src/analysis/metrics.py`
- Create: `tests/test_metrics.py`

Implements Clutch Predictability Index, ATO Coaching Report Card, and first-possession-of-quarter scouting as reusable functions.

- [ ] **Step 1: Write failing tests**

```python
# tests/test_metrics.py
from analysis.metrics import (
    compute_clutch_entropy,
    compute_ato_report_card,
    compute_quarter_opener_profile,
    clutch_predictability_delta,
)

def test_clutch_entropy_uniform_distribution():
    """Uniform distribution across 6 types should have max entropy."""
    possessions = [
        {"play_type": t, "is_clutch": True}
        for t in ["Transition", "Isolation", "Post-up", "Spot-up", "Cut/Putback", "Other"]
        for _ in range(10)
    ]
    entropy = compute_clutch_entropy(possessions)
    assert entropy > 2.5  # log2(6) ≈ 2.585

def test_clutch_entropy_single_type():
    """All possessions same type -> near-zero entropy."""
    possessions = [{"play_type": "Isolation", "is_clutch": True} for _ in range(50)]
    entropy = compute_clutch_entropy(possessions)
    assert entropy < 0.01

def test_clutch_predictability_delta():
    """Delta should be positive when clutch is more predictable (lower entropy)."""
    all_poss = [
        {"play_type": t, "is_clutch": False}
        for t in ["Transition", "Isolation", "Post-up", "Spot-up", "Cut/Putback", "Other"]
        for _ in range(20)
    ] + [
        {"play_type": "Isolation", "is_clutch": True}
        for _ in range(50)
    ]
    delta = clutch_predictability_delta(all_poss)
    assert delta > 0  # clutch is more predictable -> positive delta

def test_ato_report_card_computes_ppp():
    """ATO report card should compute points per possession."""
    ato_possessions = [
        {"points": 2, "description": "Driving Layup", "player": "Tatum"},
        {"points": 0, "description": "Missed 3PT", "player": "Brown"},
        {"points": 3, "description": "3PT Jump Shot", "player": "White"},
    ]
    card = compute_ato_report_card(ato_possessions)
    assert abs(card["ppp"] - 5 / 3) < 0.01
    assert card["total_possessions"] == 3
```

- [ ] **Step 2: Implement metrics module**

```python
# src/analysis/metrics.py
"""Novel metrics: Clutch Predictability Index, ATO Report Card, Quarter Openers."""

import math
from collections import Counter
from typing import Any

from analysis.playbook import compute_shannon_entropy


def compute_clutch_entropy(clutch_possessions: list[dict]) -> float:
    """Compute Shannon entropy of play-type distribution for clutch possessions.

    Args:
        clutch_possessions: List of dicts with 'play_type' key, pre-filtered to clutch only.

    Returns:
        Entropy in bits.
    """
    if not clutch_possessions:
        return 0.0

    counts = Counter(p["play_type"] for p in clutch_possessions)
    total = sum(counts.values())
    distribution = {k: v / total for k, v in counts.items()}
    return compute_shannon_entropy(distribution)


def clutch_predictability_delta(all_possessions: list[dict]) -> float:
    """Compute the drop in entropy from non-clutch to clutch.

    Positive value means the team becomes MORE predictable in clutch.

    Args:
        all_possessions: List of dicts with 'play_type' and 'is_clutch' keys.

    Returns:
        (non_clutch_entropy - clutch_entropy) / non_clutch_entropy as percentage.
        Returns 0 if insufficient data.
    """
    clutch = [p for p in all_possessions if p.get("is_clutch")]
    non_clutch = [p for p in all_possessions if not p.get("is_clutch")]

    if len(clutch) < 20 or len(non_clutch) < 50:
        return 0.0

    clutch_h = compute_clutch_entropy(clutch)
    non_clutch_h = compute_clutch_entropy(non_clutch)

    if non_clutch_h == 0:
        return 0.0

    return (non_clutch_h - clutch_h) / non_clutch_h


def compute_ato_report_card(ato_possessions: list[dict]) -> dict:
    """Compute ATO coaching report card.

    Args:
        ato_possessions: List of dicts with 'points', 'description', 'player' keys.

    Returns:
        Dict with ppp, total_possessions, scoring_rate, top_players, diversity_entropy.
    """
    if not ato_possessions:
        return {"ppp": 0, "total_possessions": 0, "scoring_rate": 0, "top_players": [], "diversity_entropy": 0}

    total_points = sum(p.get("points", 0) for p in ato_possessions)
    total = len(ato_possessions)
    scored = sum(1 for p in ato_possessions if p.get("points", 0) > 0)

    # Player distribution
    player_counts = Counter(p.get("player", "Unknown") for p in ato_possessions)
    top_players = [
        {"player": name, "count": count, "pct": count / total}
        for name, count in player_counts.most_common(5)
    ]

    # Play diversity (entropy of who gets the ball)
    player_dist = {k: v / total for k, v in player_counts.items()}
    diversity = compute_shannon_entropy(player_dist)

    return {
        "ppp": total_points / total,
        "total_possessions": total,
        "scoring_rate": scored / total,
        "top_players": top_players,
        "diversity_entropy": diversity,
    }


def compute_quarter_opener_profile(openers: list[dict]) -> dict:
    """Compute tendencies for first possession of each quarter.

    Args:
        openers: List of dicts with 'period', 'action_type', 'player', 'description' keys.

    Returns:
        Dict with per-quarter profiles and overall tendencies.
    """
    if not openers:
        return {}

    by_quarter = {}
    for opener in openers:
        q = opener.get("period", 0)
        if q not in by_quarter:
            by_quarter[q] = []
        by_quarter[q].append(opener)

    profiles = {}
    for q, plays in by_quarter.items():
        player_counts = Counter(p.get("player", "") for p in plays)
        action_counts = Counter(p.get("action_type", "") for p in plays)
        made = sum(1 for p in plays if p.get("shot_result") == "Made")

        profiles[f"Q{q}"] = {
            "total_games": len(plays),
            "top_player": player_counts.most_common(1)[0] if player_counts else ("", 0),
            "action_types": dict(action_counts),
            "scoring_rate": made / len(plays) if plays else 0,
        }

    return profiles
```

- [ ] **Step 3: Run metrics tests**

Run: `python -m pytest tests/test_metrics.py -v`
Expected: 4 PASS.

- [ ] **Step 4: Commit**

```bash
git add src/analysis/metrics.py tests/test_metrics.py && git commit -m "feat: novel metrics — clutch entropy, ATO report card, quarter opener profiles"
```

---

### Task 9: Strategy Shift Detector

**Files:**
- Create: `src/analysis/shifts.py`
- Create: `tests/test_shifts.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_shifts.py
from analysis.shifts import detect_shifts_zscore, detect_changepoints

def test_zscore_detects_obvious_shift():
    """A clear jump in values should be detected."""
    # 20 games at ~0.35, then 5 games at ~0.50
    values = [0.35] * 20 + [0.50] * 5
    shifts = detect_shifts_zscore(values, window=10, threshold=1.5)
    assert len(shifts) >= 1
    assert shifts[0]["index"] >= 18  # should detect around game 20

def test_zscore_no_false_positive():
    """Stable data should produce no shifts."""
    values = [0.35 + (i % 3) * 0.01 for i in range(25)]  # slight noise
    shifts = detect_shifts_zscore(values, window=10, threshold=1.5)
    assert len(shifts) == 0

def test_changepoints_with_ruptures():
    """Ruptures PELT should find a changepoint in synthetic data."""
    values = [0.35] * 30 + [0.50] * 20
    cps = detect_changepoints(values, min_size=5, penalty=5.0)
    assert len(cps) >= 1
    assert 25 <= cps[0] <= 35  # should be near index 30
```

- [ ] **Step 2: Implement shift detector**

```python
# src/analysis/shifts.py
"""Strategy shift detection using rolling z-scores and changepoint detection."""

import numpy as np
from typing import Any

try:
    import ruptures
    HAS_RUPTURES = True
except ImportError:
    HAS_RUPTURES = False


def detect_shifts_zscore(
    values: list[float],
    window: int = 10,
    threshold: float = 1.5,
) -> list[dict]:
    """Detect strategy shifts using rolling z-score analysis.

    Compares each point against the rolling mean/std of the preceding window.

    Args:
        values: Time series of metric values (one per game).
        window: Rolling window size.
        threshold: Z-score threshold for flagging a shift.

    Returns:
        List of shift dicts with index, z_score, old_mean, new_value.
    """
    if len(values) < window + 3:
        return []

    shifts = []
    arr = np.array(values, dtype=float)

    for i in range(window, len(arr)):
        window_data = arr[i - window:i]
        mean = np.mean(window_data)
        std = np.std(window_data)

        if std < 1e-10:
            continue

        z = (arr[i] - mean) / std
        if abs(z) >= threshold:
            shifts.append({
                "index": i,
                "z_score": float(z),
                "old_mean": float(mean),
                "new_value": float(arr[i]),
                "direction": "increase" if z > 0 else "decrease",
            })

    return shifts


def detect_changepoints(
    values: list[float],
    min_size: int = 5,
    penalty: float = 5.0,
) -> list[int]:
    """Detect changepoints using ruptures PELT algorithm.

    Args:
        values: Time series values.
        min_size: Minimum segment size.
        penalty: Penalty for adding a changepoint (higher = fewer changepoints).

    Returns:
        List of changepoint indices.
    """
    if not HAS_RUPTURES:
        return []

    arr = np.array(values, dtype=float).reshape(-1, 1)
    if len(arr) < min_size * 2:
        return []

    algo = ruptures.Pelt(model="rbf", min_size=min_size).fit(arr)
    result = algo.predict(pen=penalty)

    # ruptures returns breakpoints including the last index; remove it
    return [cp for cp in result if cp < len(arr)]


def detect_strategy_shifts(
    game_metrics: list[dict],
    metric_keys: list[str],
    window: int = 10,
    threshold: float = 1.5,
) -> list[dict]:
    """Detect strategy shifts across multiple metrics with coherence check.

    Args:
        game_metrics: List of per-game metric dicts (ordered by date).
        metric_keys: Which metrics to analyze.
        window: Rolling window size.
        threshold: Z-score threshold.

    Returns:
        List of shift events with corroborating signals.
    """
    all_shifts = {}

    for key in metric_keys:
        values = [g.get(key, 0) for g in game_metrics]
        shifts = detect_shifts_zscore(values, window=window, threshold=threshold)
        for s in shifts:
            idx = s["index"]
            if idx not in all_shifts:
                all_shifts[idx] = {"game_index": idx, "signals": []}
            all_shifts[idx]["signals"].append({
                "metric": key,
                "z_score": s["z_score"],
                "direction": s["direction"],
                "old_mean": s["old_mean"],
                "new_value": s["new_value"],
            })

    # Only return shifts with 2+ corroborating signals
    coherent = [s for s in all_shifts.values() if len(s["signals"]) >= 2]
    return sorted(coherent, key=lambda x: x["game_index"])
```

- [ ] **Step 3: Run shift tests**

Run: `python -m pytest tests/test_shifts.py -v`
Expected: 3 PASS.

- [ ] **Step 4: Commit**

```bash
git add src/analysis/shifts.py tests/test_shifts.py && git commit -m "feat: strategy shift detector with rolling z-scores and ruptures changepoints"
```

---

### Task 10: Prediction Generator + Grader

**Files:**
- Create: `src/analysis/predictions.py`
- Create: `src/analysis/grader.py`
- Create: `tests/test_predictions.py`
- Create: `tests/test_grader.py`

- [ ] **Step 1: Write failing tests for predictions**

```python
# tests/test_predictions.py
from analysis.predictions import generate_predictions, compute_confidence

def test_compute_confidence_high():
    assert compute_confidence(possessions=150, sigma=2.0) == "high"

def test_compute_confidence_medium():
    assert compute_confidence(possessions=75, sigma=1.2) == "medium"

def test_compute_confidence_low():
    assert compute_confidence(possessions=40, sigma=0.8) == "low"

def test_compute_confidence_below_threshold():
    assert compute_confidence(possessions=20, sigma=0.3) is None

def test_generate_predictions_returns_list():
    playbook = {
        "team": "NYK",
        "play_types": {
            "Isolation": {"poss_pct": 0.12, "ppp": 0.95, "poss": 200},
            "PRBallHandler": {"poss_pct": 0.25, "ppp": 0.88, "poss": 400},
        },
        "shot_zones": {
            "Above the Break 3": {"frequency": 0.30, "fg_pct": 0.35, "fga": 300},
            "Mid-Range": {"frequency": 0.15, "fg_pct": 0.42, "fga": 150},
        },
    }
    celtics_defense = {
        "Isolation": {"ppp_allowed": 1.05},  # bad at defending ISO
    }
    predictions = generate_predictions(playbook, celtics_defense)
    assert len(predictions) >= 1
    assert all("claim" in p and "confidence" in p for p in predictions)
```

- [ ] **Step 2: Implement prediction generator**

```python
# src/analysis/predictions.py
"""Pre-game tactical prediction generator."""

from typing import Any
from utils.constants import CONFIDENCE_LEVELS


def compute_confidence(possessions: int, sigma: float) -> str | None:
    """Determine confidence level from sample size and effect size.

    Returns 'high', 'medium', 'low', or None (don't predict).
    """
    for level in ("high", "medium", "low"):
        thresholds = CONFIDENCE_LEVELS[level]
        if possessions >= thresholds["min_possessions"] and sigma >= thresholds["min_sigma"]:
            return level
    return None


def generate_predictions(
    opponent_playbook: dict,
    celtics_defense: dict | None = None,
    celtics_offense: dict | None = None,
) -> list[dict]:
    """Generate tactical predictions based on opponent playbook analysis.

    Returns list of prediction dicts with claim, baseline, reasoning,
    verification_source, and confidence.
    """
    predictions = []
    play_types = opponent_playbook.get("play_types", {})
    shot_zones = opponent_playbook.get("shot_zones", {})
    celtics_defense = celtics_defense or {}

    # Prediction type 1: Play-type exploitation
    for pt, stats in play_types.items():
        poss = stats.get("poss", 0)
        ppp = stats.get("ppp", 0)
        poss_pct = stats.get("poss_pct", 0)

        # Check if Celtics are weak defending this play type
        defense = celtics_defense.get(pt, {})
        ppp_allowed = defense.get("ppp_allowed", 0)

        if ppp_allowed > 0 and ppp > 0:
            sigma = (ppp_allowed - ppp) / max(ppp * 0.15, 0.01)  # rough effect size
            confidence = compute_confidence(poss, abs(sigma))

            if confidence and ppp_allowed > ppp:
                predictions.append({
                    "type": "play_type_exploitation",
                    "claim": f"Opponent will run more {pt} (season avg: {poss_pct:.1%}) because Celtics allow {ppp_allowed:.2f} PPP on {pt} defense",
                    "baseline": f"{poss_pct:.1%} possession frequency, {ppp:.2f} PPP",
                    "reasoning": f"Celtics allow {ppp_allowed:.2f} PPP on {pt} — above opponent's season average of {ppp:.2f}",
                    "verification": f"Post-game Synergy {pt} possession count and PPP",
                    "confidence": confidence,
                    "sigma": sigma,
                })

    # Prediction type 2: Shot zone targeting
    for zone, stats in shot_zones.items():
        freq = stats.get("frequency", 0)
        fg_pct = stats.get("fg_pct", 0)
        fga = stats.get("fga", 0)

        if fga >= 50 and fg_pct > 0.45 and freq > 0.10:
            confidence = compute_confidence(fga, 1.0)
            if confidence:
                predictions.append({
                    "type": "shot_zone",
                    "claim": f"Opponent will target {zone} ({freq:.0%} of shots at {fg_pct:.0%} FG%)",
                    "baseline": f"{fga} attempts, {fg_pct:.1%} FG%",
                    "reasoning": f"High-efficiency zone with {freq:.0%} shot share",
                    "verification": f"Post-game ShotChartDetail zone breakdown",
                    "confidence": confidence,
                })

    return sorted(predictions, key=lambda p: {"high": 0, "medium": 1, "low": 2}.get(p["confidence"], 3))
```

- [ ] **Step 3: Write failing tests for grader**

```python
# tests/test_grader.py
from analysis.grader import grade_prediction

def test_grade_correct_direction():
    prediction = {
        "type": "play_type_exploitation",
        "claim": "Opponent will run more Isolation",
        "baseline": "8% possession frequency",
    }
    actual = {"iso_poss_pct": 0.14}  # increased from 8% to 14%
    grade = grade_prediction(prediction, actual, predicted_direction="increase", actual_direction="increase")
    assert grade["letter"] in ("A", "B")

def test_grade_wrong_direction():
    prediction = {
        "type": "play_type_exploitation",
        "claim": "Opponent will run more Isolation",
    }
    grade = grade_prediction(prediction, {}, predicted_direction="increase", actual_direction="decrease")
    assert grade["letter"] in ("D", "F")
```

- [ ] **Step 4: Implement grader**

```python
# src/analysis/grader.py
"""Post-game prediction grader with calibration tracking."""

import json
from pathlib import Path
from typing import Any

from utils.constants import OUTPUT_DIR


def grade_prediction(
    prediction: dict,
    actual_data: dict,
    predicted_direction: str,
    actual_direction: str,
    mechanism_correct: bool | None = None,
) -> dict:
    """Grade a single prediction.

    Args:
        prediction: The original prediction dict.
        actual_data: Relevant post-game data.
        predicted_direction: "increase" or "decrease"
        actual_direction: "increase" or "decrease"
        mechanism_correct: Whether the causal mechanism was right (None = unknown).

    Returns:
        Dict with letter grade, explanation, and dimensions.
    """
    direction_correct = predicted_direction == actual_direction

    if direction_correct and mechanism_correct:
        letter = "A"
        explanation = "Correct direction, correct mechanism"
    elif direction_correct and mechanism_correct is None:
        letter = "B"
        explanation = "Correct direction, mechanism not verified"
    elif direction_correct and not mechanism_correct:
        letter = "C"
        explanation = "Correct direction, wrong mechanism"
    elif not direction_correct and mechanism_correct is not None and mechanism_correct:
        letter = "C"
        explanation = "Wrong direction, but mechanism was reasonable"
    elif not direction_correct and mechanism_correct is not None and not mechanism_correct:
        letter = "F"
        explanation = "Wrong direction and wrong mechanism"
    else:
        letter = "D"
        explanation = "Wrong direction, mechanism not verified"

    return {
        "letter": letter,
        "explanation": explanation,
        "prediction": prediction,
        "actual_data": actual_data,
        "behavioral_accuracy": direction_correct,
        "mechanism_accuracy": mechanism_correct,
    }


def save_calibration_entry(
    prediction: dict,
    grade: dict,
    calibration_file: Path | None = None,
) -> None:
    """Append a prediction + grade to the calibration log."""
    cal_file = calibration_file or (OUTPUT_DIR / "calibration_log.jsonl")
    cal_file.parent.mkdir(parents=True, exist_ok=True)

    entry = {
        "confidence": prediction.get("confidence"),
        "type": prediction.get("type"),
        "correct": grade.get("behavioral_accuracy", False),
        "letter": grade.get("letter"),
    }
    with open(cal_file, "a") as f:
        f.write(json.dumps(entry) + "\n")
```

- [ ] **Step 5: Run all prediction + grader tests**

Run: `python -m pytest tests/test_predictions.py tests/test_grader.py -v`
Expected: All PASS.

- [ ] **Step 6: Commit**

```bash
git add src/analysis/predictions.py src/analysis/grader.py tests/test_predictions.py tests/test_grader.py && git commit -m "feat: prediction generator and post-game grader with calibration tracking"
```

---

### Task 11: Post-Game CLI Script

**Files:**
- Create: `scripts/postgame.py`

- [ ] **Step 1: Implement postgame script**

```python
#!/usr/bin/env python3
"""Generate a post-game prediction grading report.

Usage: python scripts/postgame.py --game-id 0022500XXX
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data.ingest import NBADataClient
from analysis.playbook import build_opponent_playbook, compute_shot_zone_distribution
from analysis.grader import grade_prediction, save_calibration_entry
from output.formatter import format_pregame_context
from output.reports import generate_postgame_report
from utils.constants import OUTPUT_DIR, LOGS_DIR, DATA_DIR, TEAM_ID_TO_ABBREV

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("postgame")


def main():
    parser = argparse.ArgumentParser(description="Generate post-game grading report")
    parser.add_argument("--game-id", required=True, help="NBA game ID (e.g., 0022500123)")
    parser.add_argument("--no-claude", action="store_true")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    client = NBADataClient()
    game_id = args.game_id

    # Load pre-game predictions if they exist
    prediction_files = list(OUTPUT_DIR.glob(f"pregame_*_{game_id}*.json"))
    if not prediction_files:
        # Try to find by pattern
        prediction_files = list(OUTPUT_DIR.glob("pregame_*.json"))

    predictions = {}
    if prediction_files:
        predictions = json.loads(prediction_files[0].read_text())
        logger.info(f"Loaded predictions from {prediction_files[0]}")
    else:
        logger.warning("No pre-game predictions found for this game")

    # Fetch actual game data
    logger.info(f"Fetching game data for {game_id}...")
    pbp = client.get_play_by_play(game_id)
    box_score = client.get_box_score(game_id)
    shot_chart = client.get_shot_chart(game_id)

    # Compute actual shot zone distribution
    actual_zones = compute_shot_zone_distribution(shot_chart)

    actual_data = {
        "shot_zones": actual_zones,
        "box_score": box_score,
        "play_by_play_events": len(pbp),
    }

    # Save actual data
    output_path = OUTPUT_DIR / f"postgame_{game_id}.json"
    output_path.write_text(json.dumps(actual_data, indent=2, default=str))
    logger.info(f"Actual game data saved: {output_path}")

    if not args.no_claude and predictions:
        logger.info("Generating post-game report via Claude...")
        report = generate_postgame_report(
            predictions_json=json.dumps(predictions, indent=2, default=str),
            actual_game_data=json.dumps(actual_data, indent=2, default=str),
            opponent_name=predictions.get("team", "OPP"),
        )
        report_path = OUTPUT_DIR / f"postgame_{game_id}.md"
        report_path.write_text(report)
        print("\n" + "=" * 60)
        print("POST-GAME REPORT")
        print("=" * 60)
        print(report)
    else:
        print(json.dumps(actual_data, indent=2, default=str))

    logger.info("Done.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

```bash
git add scripts/postgame.py && git commit -m "feat: post-game CLI script with prediction grading"
```

---

### Task 12: Backfill Script

**Files:**
- Create: `scripts/backfill.py`

- [ ] **Step 1: Implement backfill script**

```python
#!/usr/bin/env python3
"""Initial data backfill — fetches current season data for all teams.

Usage: python scripts/backfill.py [--teams BOS,NYK] [--games 10]
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data.ingest import NBADataClient
from data.schedule import get_opponent_game_ids
from utils.constants import TEAM_IDS, DATA_DIR, LOGS_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("backfill")


def main():
    parser = argparse.ArgumentParser(description="Backfill NBA data")
    parser.add_argument("--teams", type=str, default="all", help="Comma-separated team abbreviations or 'all'")
    parser.add_argument("--games", type=int, default=10, help="Recent games per team")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    client = NBADataClient()
    teams = list(TEAM_IDS.keys()) if args.teams == "all" else args.teams.upper().split(",")

    total_requests = 0
    failures = 0

    for abbrev in teams:
        team_id = TEAM_IDS.get(abbrev)
        if not team_id:
            logger.warning(f"Unknown team: {abbrev}")
            continue

        logger.info(f"--- Backfilling {abbrev} ---")

        # Team-level data
        try:
            client.get_synergy_play_types(team_id)
            total_requests += 1
        except Exception as e:
            logger.error(f"Synergy failed for {abbrev}: {e}")
            failures += 1

        try:
            game_log = client.get_team_game_log(team_id)
            total_requests += 1
        except Exception as e:
            logger.error(f"Game log failed for {abbrev}: {e}")
            failures += 1
            continue

        # Game-level data
        game_ids = get_opponent_game_ids(game_log, n=args.games)
        for gid in game_ids:
            for fetch_fn, name in [
                (client.get_play_by_play, "PBP"),
                (client.get_shot_chart, "shots"),
                (client.get_box_score, "box"),
            ]:
                try:
                    if name == "shots":
                        fetch_fn(gid, team_id=team_id)
                    else:
                        fetch_fn(gid)
                    total_requests += 1
                except Exception as e:
                    logger.error(f"{name} failed for {gid}: {e}")
                    failures += 1

    logger.info(f"Backfill complete. Requests: {total_requests}, Failures: {failures}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

```bash
git add scripts/backfill.py && git commit -m "feat: data backfill script for initial population"
```

---

## Phase 3: Static Site (Minimal)

### Task 13: Astro Site Setup

**Files:**
- Create: `site/` directory with Astro project

- [ ] **Step 1: Initialize Astro project**

Run:
```bash
cd /Users/upneja/Projects/celticsML && npm create astro@latest site -- --template minimal --no-install && cd site && npm install
```

- [ ] **Step 2: Create layout and index page**

Create `site/src/layouts/Layout.astro`:
```astro
---
interface Props { title: string; }
const { title } = Astro.props;
---
<!doctype html>
<html lang="en">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width" />
    <title>{title} | CelticsML</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 800px; margin: 0 auto; padding: 2rem; background: #0a0a0a; color: #e0e0e0; }
        h1, h2, h3 { color: #00854a; }
        a { color: #00854a; }
        .grade-A { color: #22c55e; } .grade-B { color: #84cc16; }
        .grade-C { color: #eab308; } .grade-D { color: #f97316; }
        .grade-F { color: #ef4444; }
        .stat { font-weight: bold; color: #fff; }
        nav { border-bottom: 1px solid #333; padding-bottom: 1rem; margin-bottom: 2rem; }
        nav a { margin-right: 1.5rem; text-decoration: none; }
    </style>
</head>
<body>
    <nav>
        <a href="/">CelticsML</a>
        <a href="/reports">Reports</a>
        <a href="/leaderboards">Leaderboards</a>
        <a href="/track-record">Track Record</a>
        <a href="/about">About</a>
    </nav>
    <slot />
</body>
</html>
```

Create `site/src/pages/index.astro`:
```astro
---
import Layout from '../layouts/Layout.astro';
---
<Layout title="Home">
    <h1>CelticsML</h1>
    <p>Automated tactical analytics for the Boston Celtics. Pre-game predictions. Post-game grades. No fluff.</p>
    <h2>Latest Reports</h2>
    <p><em>Reports will appear here once generated.</em></p>
</Layout>
```

- [ ] **Step 3: Add script to generate report pages from output JSON/MD**

Create `scripts/build_site.py`:
```python
#!/usr/bin/env python3
"""Copy generated reports into the Astro site for building."""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from utils.constants import OUTPUT_DIR

SITE_DIR = Path(__file__).parent.parent / "site" / "src" / "pages" / "reports"


def main():
    SITE_DIR.mkdir(parents=True, exist_ok=True)

    for md_file in OUTPUT_DIR.glob("*.md"):
        # Convert to Astro page
        content = md_file.read_text()
        slug = md_file.stem
        astro_content = f"""---
import Layout from '../../layouts/Layout.astro';
---
<Layout title="{slug}">
<article>
{content}
</article>
</Layout>
"""
        (SITE_DIR / f"{slug}.astro").write_text(astro_content)
        print(f"Generated: reports/{slug}")

    print(f"Done. Build site with: cd site && npm run build")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Commit**

```bash
git add site/ scripts/build_site.py && git commit -m "feat: minimal Astro site with Celtics green theme"
```

---

## Phase 4: Commentary Mining (Deferred)

### Task 14: Whisper Pipeline

**Files:**
- Create: `src/data/highlights.py`

This task is intentionally deferred to Phase 4. Implementation outline:

- [ ] **Step 1: Implement highlight download + transcription**

```python
# src/data/highlights.py
"""Download and transcribe NBA game highlights from YouTube."""

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def download_highlights(search_query: str, output_dir: Path) -> Path | None:
    """Download extended highlights from YouTube using yt-dlp.

    Args:
        search_query: e.g., "Celtics vs Knicks extended highlights March 2026"
        output_dir: Where to save the video.

    Returns:
        Path to downloaded file, or None on failure.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "highlights.mp4"

    if output_path.exists():
        logger.info(f"Highlights already downloaded: {output_path}")
        return output_path

    try:
        cmd = [
            "yt-dlp",
            f"ytsearch1:{search_query}",
            "-f", "bestaudio[ext=m4a]/best",
            "-o", str(output_path),
            "--no-playlist",
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return output_path
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        logger.error(f"yt-dlp failed: {e}")
        return None


def transcribe_audio(audio_path: Path, model_size: str = "medium") -> str:
    """Transcribe audio using Whisper.

    Args:
        audio_path: Path to audio/video file.
        model_size: Whisper model size (small/medium/large-v3).

    Returns:
        Transcription text.
    """
    try:
        import whisper
        model = whisper.load_model(model_size)
        result = model.transcribe(str(audio_path))
        return result["text"]
    except ImportError:
        logger.error("whisper not installed. Run: pip install openai-whisper")
        return ""


def extract_tactical_observations(transcript: str) -> dict:
    """Use Claude to extract structured tactical observations from commentary.

    This is a placeholder — actual implementation uses the Claude API
    with a structured extraction prompt.
    """
    # TODO: Implement with Claude API structured extraction
    return {
        "play_types_mentioned": [],
        "defensive_schemes": [],
        "adjustments": [],
        "matchup_observations": [],
        "raw_transcript": transcript,
    }
```

- [ ] **Step 2: Commit**

```bash
git add src/data/highlights.py && git commit -m "feat: highlight download and Whisper transcription pipeline (Phase 4)"
```

---

## Run All Tests

- [ ] **Final verification**

Run: `cd /Users/upneja/Projects/celticsML && python -m pytest tests/ -v`
Expected: All tests pass.

---

## Summary

| Task | What | Phase |
|------|------|-------|
| 1 | Project scaffolding + constants | 1 |
| 2 | Data ingestion (nba_api + caching) | 1 |
| 3 | Schedule module | 1 |
| 4 | Utility modules (Bayes, garbage time, possession classifier) | 1 |
| 5 | Opponent playbook builder | 1 |
| 6 | Claude report generation | 1 |
| 7 | Pre-game CLI script (end-to-end) | 1 |
| 8 | Novel metrics (clutch entropy, ATO, quarter openers) | 2 |
| 9 | Strategy shift detector | 2 |
| 10 | Prediction generator + grader | 2 |
| 11 | Post-game CLI script | 2 |
| 12 | Backfill script | 2 |
| 13 | Astro site setup | 3 |
| 14 | Whisper pipeline (deferred) | 4 |

After Task 7, you can generate your first pre-game report and post it on Twitter. Everything after that makes the analysis deeper and the product more polished.
