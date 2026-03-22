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
