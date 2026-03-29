# CelticsML

Automated basketball analytics pipeline that generates AI-powered tactical scouting reports for Boston Celtics games. Ingests live NBA data, computes novel metrics, and synthesizes natural-language reports via Claude — every prediction is specific, data-backed, and graded after the game.

---

## What It Does

Before each game, CelticsML pulls the opponent's last 10 games from the NBA API, runs statistical analysis across play types, shot zones, and situational tendencies, then passes structured results to Claude to write a tactical scouting report. After the game, it grades its own predictions.

**Pipeline overview:**

```
NBA API (nba_api, cdn.nba.com)
        ↓
  Data ingestion + disk cache
        ↓
  Statistical analysis engine
        ↓
  Claude API (claude-sonnet)
        ↓
  Pre-game report + tweet (Markdown + .txt)
```

---

## Reports Generated

Each pre-game report contains three sections, all constrained to specific numbers — no generic observations:

**1. Opponent Play-Type Profile**
- Synergy play-type frequency and efficiency (PPP, eFG%) for all 11 play types
- Shannon entropy score: quantifies how predictable the opponent's offensive scheme is

**2. Shot Zone Distribution**
- FG% and frequency for each zone (Restricted Area, Mid-Range, Corner 3, Above-Break 3, etc.)
- Sourced from `ShotChartDetail` across the last 10 games

**3. Situational Tendencies**
- **After-timeout (ATO) analysis**: who gets the ball, what play type, scoring rate
- **Quarter-opener tendencies**: first offensive action of each period — player, shot type, outcome

**Claude synthesis prompt enforces:**
- Every sentence must contain a specific number or comparison
- Basketball language, not stats jargon ("pick-and-roll" not "PRBallHandler PPP")
- Actionable framing: "The Celtics should X" not "the data suggests Y"
- Max 800 words; ends with a "Key matchup to watch" section

A companion tweet is also generated — one sentence of the most surprising finding, two supporting numbers, and the implication.

---

## Novel Metrics

| Metric | What It Measures |
|--------|-----------------|
| **Clutch Predictability Index** | Shannon entropy on play-type distribution in clutch time (last 5 min, within 5 pts) vs. normal play. Drop in entropy = team becomes predictable when it matters. |
| **ATO Coaching Report Card** | PPP, play-type diversity, and ball-handler identity on first possession after every timeout. Tracks entropy of a coach's timeout playbook. |
| **First-Possession-of-Quarter Scouting** | Who touches the ball first each quarter, what they do with it, and whether that correlates with offensive efficiency for the period. |
| **Bayesian Shrinkage Estimates** | All conditional shooting rates use beta-binomial shrinkage with published NBA priors (3P%: α=73.2, β=137.3) to prevent small-sample overconfidence. |
| **Garbage Time Filter** | Replicates Cleaning the Glass methodology: Q4 only, margin ≥25 at 12-9 min / ≥20 at 9-6 min / ≥10 at 6-0 min, and ≤2 combined starters on court. |

---

## Tech Stack

| Layer | Tools |
|-------|-------|
| **Data** | `nba_api`, `pbpstats`, `cdn.nba.com` schedule API |
| **Analysis** | `pandas`, `scipy`, `ruptures` (changepoint detection) |
| **Statistics** | Empirical Bayes (beta-binomial), Shannon entropy, z-score rolling windows |
| **AI synthesis** | Anthropic Claude (`claude-sonnet-4-20250514`) |
| **Visualization** | `plotly` |
| **Testing** | `pytest`, 20+ unit tests |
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
      playbook.py      # Opponent playbook builder (play types, shot zones, ATO, openers)
    output/
      formatter.py     # Format computed analysis into structured Claude prompt context
      reports.py       # Claude API integration — pregame reports, postgame grades, tweets
    utils/
      bayes.py         # Beta-binomial shrinkage (3P%, 2P%, FT%)
      garbage_time.py  # Garbage time filter (Cleaning the Glass methodology)
      possession.py    # Heuristic play-type classifier from PBP descriptions
      constants.py     # Team IDs, shot zones, Synergy types, API config
  scripts/
    pregame.py         # CLI entry point — run before each Celtics game
  tests/               # pytest unit tests for all statistical computations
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

---

## Data & Caching

All NBA API responses are cached to `data/` on first fetch and reused on subsequent runs. Historical game data is immutable — only the current season's schedule and team stats need refreshing. Rate limiting is enforced at 1.5 seconds between requests with 3x exponential backoff on failures.

---

## What This Is Not

- Not a betting or fantasy tool
- Not real-time (pre-game and post-game only)
- Not trying to replicate Second Spectrum (no raw tracking data)
- Not a general NBA analytics tool — Celtics-first, opponent analysis secondary
