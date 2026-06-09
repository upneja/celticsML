# CelticsML

Pre-game basketball analytics pipeline for Boston Celtics games. Pulls the opponent's recent games from the NBA API, computes a tactical profile — play-type tendencies, shot zones, after-timeout behavior — and has Claude synthesize it into a scouting report where every sentence is backed by a specific number.

---

## What It Does

Before a Celtics game, CelticsML finds the opponent (from the live NBA schedule or a `--opponent` flag), pulls their last 10 games, runs statistical analysis across play types, shot zones, and situational tendencies, then passes the structured results to Claude to write a tactical scouting report and a companion tweet.

**Pipeline overview:**

```
NBA API (nba_api, cdn.nba.com)
        ↓
  Data ingestion + disk cache
        ↓
  Opponent playbook builder
        ↓
  Claude API (claude-sonnet-4)
        ↓
  Pre-game report + tweet (Markdown + .txt)
```

---

## Reports Generated

Each pre-game report is built from three computed sections, all constrained to specific numbers — no generic observations:

**1. Opponent Play-Type Profile**
- Synergy play-type frequency and efficiency (possession share, PPP, eFG%)
- Shannon entropy score over the play-type distribution: quantifies how predictable the opponent's offensive scheme is, in bits

**2. Shot Zone Distribution**
- FG% and frequency for each zone (Restricted Area, Mid-Range, Corner 3, Above-Break 3, etc.)
- Sourced from `ShotChartDetail` across the last 10 games

**3. Situational Tendencies**
- **After-timeout (ATO) analysis**: the first scoring attempt or turnover after each timeout — who took it, what kind of action, and the overall ATO scoring rate
- **Quarter-opener tendencies**: the first offensive action of each period — player, shot type, outcome

**Claude synthesis prompt enforces:**
- Every sentence must contain a specific number or comparison
- Basketball language, not stats jargon ("pick-and-roll" not "PRBallHandler PPP")
- Actionable framing: "The Celtics should X" not "the data suggests Y"
- Max 800 words; ends with a "Key matchup to watch" section

A companion tweet is also generated — the single most surprising finding, supporting numbers, and the implication.

---

## Implemented and Tested, Not Yet in the Pipeline

These modules are written and covered by unit tests, but the pre-game CLI does not call them yet:

| Module | What It Does |
|--------|-------------|
| **Post-game grader** (`output/reports.py`) | Claude prompt + function that grades each pre-game prediction A–F against actual game data. Needs a `postgame.py` CLI to wire it up. |
| **Bayesian shrinkage** (`utils/bayes.py`) | Beta-binomial shrinkage with published NBA priors (3P%: α=73.2, β=137.3) to prevent small-sample overconfidence in shooting rates. |
| **Garbage time filter** (`utils/garbage_time.py`) | Cleaning the Glass methodology: Q4 only, margin thresholds by time remaining, ≤2 combined starters on court. |
| **Play-type classifier** (`utils/possession.py`) | Heuristic classifier that buckets play-by-play possessions into Transition / Isolation / Post-up / Spot-up / Cut-Putback. |

---

## Tech Stack

| Layer | Tools |
|-------|-------|
| **Data** | `nba_api`, `cdn.nba.com` schedule API, `requests` |
| **Statistics** | Shannon entropy, empirical Bayes (beta-binomial), frequency/efficiency profiles |
| **AI synthesis** | Anthropic Claude (`claude-sonnet-4-20250514`) |
| **Testing** | `pytest` — 34 unit tests |
| **Runtime** | Python 3.11+, `pyproject.toml` |

---

## Project Structure

```
celticsML/
  src/
    data/
      ingest.py        # NBADataClient — API calls with disk cache, rate limiting, retry
      schedule.py      # Find next Celtics game, extract opponent game IDs
    analysis/
      playbook.py      # Opponent playbook builder (play types, entropy, shot zones, ATO, openers)
    output/
      formatter.py     # Format computed analysis into structured Claude prompt context
      reports.py       # Claude API integration — pre-game report, tweet, post-game grader (unwired)
    utils/
      bayes.py         # Beta-binomial shrinkage (3P%, 2P%, FT%)
      garbage_time.py  # Garbage time filter (Cleaning the Glass methodology)
      possession.py    # Heuristic play-type classifier from PBP descriptions
      constants.py     # Team IDs, shot zones, Synergy types, API config
  scripts/
    pregame.py         # CLI entry point — run before each Celtics game
  tests/               # 34 pytest unit tests for the data client and statistical computations
  data/                # Cached API responses (gitignored)
  output/              # Generated reports (gitignored)
  logs/                # Run logs (gitignored)
```

---

## How to Run

### Setup

```bash
git clone https://github.com/upneja/celticsML.git
cd celticsML
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file (not committed):
```
ANTHROPIC_API_KEY=sk-ant-...
```

### Generate a pre-game report

```bash
# Auto-detect next Celtics game from live schedule
python scripts/pregame.py

# Target a specific opponent by abbreviation
python scripts/pregame.py --opponent NYK

# Run analysis only, skip Claude (no API key needed)
python scripts/pregame.py --opponent MIA --no-claude

# Analyze more/fewer recent games (default: 10)
python scripts/pregame.py --games 15
```

Output files are written to `output/`:
- `pregame_{OPP}_{date}.json` — raw computed analysis
- `pregame_{OPP}_{date}.md` — full scouting report
- `pregame_{OPP}_{date}_tweet.txt` — tweet-optimized insight

### Run tests

```bash
pytest
```

34 tests cover the data client (caching, rate limiting, retry), playbook computations (entropy, shot zones, ATO, quarter openers), Bayesian shrinkage, the garbage time filter, and the play-type classifier.

---

## Data & Caching

All NBA API responses are cached to `data/` on first fetch and reused on subsequent runs. Historical game data is immutable — only the current season's schedule and team stats need refreshing. Rate limiting is enforced at 1.5 seconds between requests with 3 retries on exponential backoff.

---

## What This Is Not

- Not a betting or fantasy tool
- Not real-time (pre-game analysis only — post-game grading is built but not yet wired to a CLI)
- Not trying to replicate Second Spectrum (no raw tracking data)
- Not a general NBA analytics tool — Celtics-first, opponent analysis secondary
