# CelticsML V1 — Design Spec

## What This Is

An automated basketball analytics pipeline that produces pre-game tactical predictions and post-game graded analysis for every Boston Celtics game. Output is published to a website (full reports) and Twitter/X (sharpest single insights). Every prediction is falsifiable and graded publicly.

## What Makes This Different

Nobody does this. Cleaning the Glass gives you stats without predictions. Thinking Basketball gives you film without accountability. DFS communities give you matchup exploitation without tactical depth. CelticsML posts specific, data-backed tactical predictions before games and publicly grades itself after.

The technical differentiators:
- **Shannon entropy-based Clutch Predictability Index** — genuinely novel metric
- **First-possession-of-quarter scouting** — zero public analysis exists anywhere
- **Bayesian changepoint detection on strategy metrics** — nobody automates this for basketball
- **After-timeout play-type diversity tracking** — exists nowhere publicly
- **Prediction grading with calibration tracking** — transparent accountability

---

## Architecture: Approach A (Scripts + Static Site)

```
nba_api / pbpstats / YouTube
        |
   Python scripts (data ingestion + analysis)
        |
   Claude API (natural language synthesis)
        |
   JSON output files
        |
   Static site (Next.js or Astro) + Twitter posts
```

No database. JSON files on disk. No server. Run scripts manually or via cron before/after games.

---

## Data Layer

### Sources (all free)

| Source | What | Package/Method |
|--------|------|----------------|
| `nba_api` | Play-by-play, box scores, shot charts, Synergy play types, matchups, tracking stats, hustle stats, lineups | `pip install nba_api` |
| `pbpstats` | Possession-level data, lineup tracking, start-type classification (transition/halfcourt) | `pip install pbpstats` |
| `cdn.nba.com` | Live game data, schedule JSON | Direct HTTP |
| YouTube | Extended highlights (NBA official), Mazzulla pressers, CLNS Media | `yt-dlp` |
| `official.nba.com` | Referee assignments, coach's challenge outcomes | Scrape |
| Basketball Reference | Historical ref-to-game mapping | Scrape |

### Key Endpoints

- **`PlayByPlayV3`** — every event with timestamps, scores, shot coordinates, event types
- **`SynergyPlayTypes`** — 11 play-type classifications with frequency and PPP (season-level aggregates, free)
- **`LeagueSeasonMatchups`** — defender-vs-attacker stats (FG%, AST, TOV, BLK per matchup pair)
- **`ShotChartDetail`** — every shot with x/y coordinates and shot zone classification
- **`LeagueDashLineups`** — 2-through-5-man lineup performance stats
- **`LeagueDashPtStats`** — tracking aggregates (drives, touches, speed, catch-and-shoot, pull-up)
- **`LeagueDashPtDefend`** — defensive contested shot rates by zone
- **`LeagueHustleStatsPlayer`** — deflections, contested shots, screen assists, loose balls
- **`BoxScoreAdvancedV2`** — per-game OffRtg, DefRtg, pace, TS%, USG%
- **`GameRotation`** — player stint IN/OUT times for rotation analysis
- **`BoxScoreSummaryV2`** — officials dataset (ref IDs per game)

### Storage Structure

```
data/
  schedule/
    2025-26_schedule.json
  games/{game_id}/
    play_by_play.json
    box_score.json
    box_score_advanced.json
    shot_chart.json
    matchups.json
    rotation.json
    commentary_transcript.json     # Whisper on highlight audio
  teams/{team_id}/
    synergy_play_types.json        # current season
    tracking_stats.json
    hustle_stats.json
    lineup_stats.json
  refs/
    assignments.json               # current day
    historical_stats.json          # ref-to-game history
  predictions/
    {game_id}_pregame.json
    {game_id}_postgame_grade.json
  analysis/
    clutch_predictability_index.json
    strategy_shifts.json
    ato_report_cards.json
    quarter_openers.json
```

### Rate Limiting Strategy

- 1 request per 1-2 seconds for bulk collection
- Cache aggressively — historical game data never changes
- Store raw JSON before processing
- Retry with exponential backoff on 429/500 errors
- `nba_api` handles required headers automatically

---

## Analysis Engine

### Module 1: Opponent Playbook Builder

**Input**: Last 10 games of the upcoming opponent (play-by-play, Synergy play types, shot charts, tracking stats, matchup data)

**Computations**:
- Play-type frequency distribution (from `SynergyPlayTypes`)
- Shot zone distribution with rolling trends (from `ShotChartDetail`)
- Defensive scheme proxies: opponent shot distribution against them (mid-range rate as proxy for drop coverage, rim rate for switching)
- Player-level tendencies: who gets the ball in what situations, efficiency by play type
- Matchup vulnerability scan: cross-reference opponent players against Celtics defenders via `LeagueSeasonMatchups`
- ATO tendencies: play-by-play timeout events → next possession analysis
- First-possession-of-quarter patterns
- Clutch play-type distribution + entropy score

**Output**: Structured JSON with all computed metrics, fed to Claude for natural language synthesis.

### Module 2: Strategy Shift Detector

**Input**: Rolling game-by-game metrics for any team

**Computations**:
- Z-score rolling window (5-game and 10-game) on: shot zone distribution, play-type frequencies, pace, transition frequency, lineup rotation timing
- Bayesian changepoint detection via `ruptures` PELT algorithm for retrospective season-phase segmentation
- Cross-metric coherence check: require 2+ correlated signals before flagging a shift
- Threshold: 1.5 standard deviations from rolling baseline, sustained 3+ games

**Output**: Flagged shifts with magnitude, direction, start date, and corroborating signals.

### Module 3: Pre-Game Prediction Generator

**Input**: Opponent playbook + strategy shifts + Celtics recent data + ref assignments + schedule context

**Prediction types** (ranked by measurability):
1. **Pace prediction** — both teams' pace rankings → expected possessions (directly measurable)
2. **Play-type frequency shifts** — "Opponent will run more/less [play type] because [data]" (measurable via Synergy)
3. **Shot zone targeting** — "Celtics should attack [zone] because [defensive weakness]" (measurable via `ShotChartDetail`)
4. **Transition exploitation** — "Opponent's transition defense ranks [X], expect [Y]" (measurable via tracking)
5. **Matchup targeting** — "Hunt [player] in PnR because [matchup data]" (measurable via `BoxScoreMatchupsV3`)

Each prediction includes:
- The specific claim (directional, not point estimates)
- The baseline number
- The reason for deviation
- The data source for post-game verification
- Confidence level: derived from sample size and effect size, not vibes. Scale: **High** (100+ possessions, effect > 1.5 sigma), **Medium** (50-100 possessions, effect > 1.0 sigma), **Low** (30-50 possessions or effect 0.5-1.0 sigma). Below 30 possessions or <0.5 sigma: don't make the prediction.

### Module 4: Post-Game Grader

**Input**: Pre-game predictions + actual game data

**Grading dimensions**:
1. **Behavioral accuracy**: Did the team/opponent do what we predicted? (directional)
2. **Impact accuracy**: Did the recommendation have value? (efficiency)
3. **Causal accuracy**: Was the mechanism correct? (requires commentary cross-reference)

**Letter grades**: A (correct direction + mechanism + impact), B (correct direction + partial mechanism), C (one of two correct), D (wrong but reasonable), F (wrong direction + wrong mechanism)

**Internal calibration**: Log every prediction with confidence level. After 50+ predictions, build calibration plots. Track hit rate by prediction type to identify what we're good at vs. noise.

### Module 5: Novel Metrics

**Clutch Predictability Index**:

*The challenge*: Synergy play types are season-level aggregates only — no per-possession classification. We cannot directly compute play-type distributions in clutch time from Synergy data.

*The solution*: Use a heuristic classifier on `pbpstats` possession-level data + play-by-play action descriptions. Classification tiers:
- **High confidence** (classifiable from PBP): Transition (short possession after live-ball turnover/rebound, <8 sec), Post-up (action description contains "post up"/"hook"/"fadeaway" from the block), Cut/Putback (offensive rebound → immediate shot, or "cutting layup"/"alley oop" in description)
- **Medium confidence** (inferable from context): Isolation (single player usage, no assist, >7 seconds of clock, non-transition), Spot-up (catch-and-shoot with assist, player stationary per shot description)
- **Not classifiable from PBP**: PnR ball handler vs. PnR roll man, Handoff, Off-screen (these require tracking data to distinguish)
- **Taxonomy**: Collapse 11 Synergy types → 6 classifiable types: {Transition, Isolation, Post-up, Spot-up, Cut/Putback, Other}. "Other" is a catch-all for PnR/handoff/off-screen actions.
- **Expected coverage**: ~60-70% of possessions get a specific label; 30-40% fall into "Other"
- **Validation**: Compare our season-level distribution against Synergy's known distribution. If our Isolation rate is 8% and Synergy says 8.5%, classifier is working. If they diverge >3 percentage points, recalibrate heuristics.

*The metric*: Compute Shannon entropy `H = -sum(p_i * log2(p_i))` on this 6-type distribution for clutch (last 5 min, within 5 points) vs. non-clutch possessions. The DROP in entropy = "predictability tax" in crunch time. Rank all 30 teams weekly.

*Fallback*: If heuristic classification proves too noisy after validation, pivot to a simpler but still novel metric: **clutch shot-type entropy** using shot location zones (6 zones from `ShotChartDetail`) instead of play types. This requires zero classification — just shot chart data filtered by clutch time. Less rich, but still novel and fully reliable.

**First-Possession-of-Quarter Scouting**:
- Filter play-by-play: `EVENTMSGTYPE=12` (period begin) → find first offensive action
- Track: who gets first touch, shot type, shot location, play type (from action description)
- Build per-team profiles by quarter, by game state (leading/trailing)

**ATO Coaching Report Card**:
- Filter play-by-play: `EVENTMSGTYPE=9` (timeout) → next offensive possession
- Compute: PPP, play-type distribution (vs. normal distribution), who gets the ball
- Track diversity over time (entropy of ATO play-type distribution)
- Compare coach-to-coach

**Coach's Challenge Decision Model**:
- Scrape challenge outcomes from `official.nba.com`
- For each challenge: game state (score, time, foul situation), expected value of overturning
- Build "should have challenged" model based on expected value
- Grade each coach's challenge decisions

### Module 6: Commentary Mining

**Pipeline**:
1. Download extended highlights from YouTube via `yt-dlp`
2. Extract audio track
3. Transcribe with Whisper (large-v3) — consider Whisper Courtside Edition pipeline (arXiv:2602.18966) for NBA-specific accuracy improvements
4. Pass transcript to Claude with structured extraction prompt → play types, schemes, adjustments, matchup observations as JSON
5. Cross-reference commentary observations against computed metrics
6. Store as `commentary_transcript.json` per game

**Use cases**: Validate strategy shift detections, add qualitative context to quantitative findings, identify play names for possessions.

### Module 7: Statistical Rigor

**Empirical Bayes shrinkage** on all conditional probabilities:
- Beta-binomial model with published NBA priors: 3P% alpha=73.2, beta=137.3; 2P% alpha=54.9, beta=60.7
- Display both raw and Bayesian-adjusted estimates
- Especially important for conditional chains with 3+ conditions

**Sample size awareness**:
- Cap conditional chains at 2-3 conditions
- Player + play type + broad game state = sweet spot
- Require 50+ possessions for any player-level conditional
- Use multi-season aggregation when needed

**Garbage time filter** (replicate Cleaning the Glass):
- Q4 only; margin >= 25 (12-9 min), >= 20 (9-6 min), >= 10 (6-0 min)
- AND 2 or fewer combined starters on court
- Once exits garbage time, can't re-enter unless margin rebuilds
- Apply to all computed metrics

---

## Output Layer

### Website (Static Site)

**Tech**: Astro or Next.js static export. Hosted on Vercel (free tier). Markdown/MDX for report content. Plotly or D3 for interactive charts.

**Pages**:
- **Home**: Latest pre-game and post-game reports
- **Pre-game report** (per game): Opponent playbook, 3 key predictions, ref scouting card, fatigue context
- **Post-game report** (per game): Prediction grades, what happened, strategy shifts detected, ATO report
- **Leaderboards**: Clutch Predictability Index (all 30 teams), ATO coaching rankings, strategy shift tracker
- **Track record**: Cumulative prediction accuracy, calibration chart, hit rate by category
- **About**: Methodology, data sources, what this is and isn't

**Design principle**: Every element must be useful. No filler, no generic stats you can get on NBA.com. If removing a section wouldn't make the report worse, remove it.

### Twitter/X Output

Each report generates one tweet-optimized insight — the single most surprising or actionable finding. Format:

```
[FINDING in 1-2 sentences]

[SUPPORTING DATA — 1-2 numbers]

[IMPLICATION — what it means]

Full report: [link]
```

Example:
```
The Knicks are 47% more predictable in clutch time than during normal play.
Brunson isolation jumps from 8% to 41% of clutch possessions.

If you're game-planning against NY in a close game, just pack the paint and dare anyone else to beat you.

Full breakdown: celticsml.com/knicks-clutch
```

### Report Generation via Claude

Feed Claude structured JSON (computed metrics, not raw data) with a system prompt that enforces:
- No generic observations ("both teams played hard")
- Every sentence must contain a specific number or comparison
- Basketball language, not stats jargon
- Actionable framing ("the Celtics should X" not "the data suggests Y")
- Brevity: pre-game reports max 800 words, post-game max 1000 words

Use RAG pattern: Claude gets the computed analysis as context, not raw play-by-play. The analysis engine does the math; Claude does the translation.

---

## Project Structure

```
celticsML/
  src/
    data/
      ingest.py          # Pull data from nba_api, pbpstats, cdn.nba.com
      schedule.py         # Get upcoming games, ref assignments
      highlights.py       # Download + transcribe highlights
    analysis/
      playbook.py         # Opponent playbook builder
      shifts.py           # Strategy shift detector (changepoint detection)
      predictions.py      # Pre-game prediction generator
      grader.py           # Post-game prediction grader
      metrics.py          # Novel metrics (clutch entropy, ATO, quarter openers)
      matchups.py         # Defender-vs-attacker analysis
      refs.py             # Referee tendency analysis
    output/
      reports.py          # Claude API integration for report generation
      website.py          # Generate static site content (JSON/MDX)
      twitter.py          # Generate tweet-optimized summaries
    utils/
      bayes.py            # Empirical Bayes shrinkage
      garbage_time.py     # Garbage time filter
      possession.py       # Possession identification helpers
      constants.py        # Team IDs, play type mappings, etc.
  site/                   # Astro/Next.js static site
  data/                   # Cached data (gitignored)
  output/                 # Generated reports
  scripts/
    pregame.py            # CLI: generate pre-game report for next Celtics game
    postgame.py           # CLI: generate post-game report for latest Celtics game
    weekly.py             # CLI: generate weekly leaderboards
  requirements.txt
  README.md
```

---

## Implementation Sequence

### Phase 1: Data Pipeline + First Report (Week 1)
- Set up `nba_api` + `pbpstats` data ingestion
- Build opponent playbook module (play types, shot zones, matchup vulnerabilities)
- Connect to Claude API for report generation
- Generate first pre-game report manually
- Publish to a basic static site

### Phase 2: Novel Metrics + Predictions (Week 2)
- Implement Clutch Predictability Index
- Implement first-possession-of-quarter scouting
- Implement ATO analysis
- Build pre-game prediction generator
- Start posting on Twitter

### Phase 3: Post-Game Grading + Strategy Shifts (Week 3)
- Build post-game grader
- Implement strategy shift detector (rolling z-scores + changepoint detection)
- Build prediction calibration tracker
- Implement garbage time filter

### Phase 4: Commentary Mining + Polish (Week 4)
- Whisper pipeline for highlight transcription
- Commentary extraction via Claude
- Ref scouting reports
- Coach's challenge decision model
- Website polish: leaderboards, track record page

---

## Kill Switches

1. **If after 10 games, zero predictions are graded A or B**: The analysis isn't producing actionable insights. Rethink which prediction types to focus on.
2. **If nba_api endpoints break or get rate-limited aggressively**: Pivot to `pbpstats` API + pre-scraped datasets (DomSamangy repos on GitHub).
3. **If Claude's basketball language output is consistently wrong or generic**: Switch to more structured templates with less LLM freedom, or fine-tune prompts with real scouting report examples.
4. **If Twitter engagement is zero after 20 posts**: The content isn't resonating. Get feedback from basketball analytics Twitter community on what's interesting vs. noise.

---

## What This Is NOT

- Not a betting tool (no point spreads, no over/unders)
- Not a fantasy tool (no player projections)
- Not trying to replicate Second Spectrum (no raw tracking data)
- Not a general NBA tool (Celtics-first, league-wide metrics secondary)
- Not a real-time in-game tool (pre-game and post-game only for V1)

---

## Key Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `nba_api` | latest | NBA stats API wrapper |
| `pbpstats` | latest | Possession-level play-by-play enrichment |
| `anthropic` | latest | Claude API for report generation |
| `ruptures` | latest | Changepoint detection for strategy shifts |
| `scipy` | latest | Statistical tests, beta distribution for Bayes |
| `pandas` | latest | Data manipulation |
| `openai-whisper` | latest | Audio transcription |
| `yt-dlp` | latest | YouTube highlight/presser download |
| `plotly` | latest | Interactive charts for website |
| `kats` | latest | Bayesian changepoint detection (optional, can start with ruptures only) |
| `astro` | latest | Static site generation (chosen over Next.js — pure static output, simpler) |

---

## Operational Concerns

### Initial Data Backfill

On first run, need the current season's data for all 30 teams. At ~10 endpoints per game, ~1200 games played by mid-season, 1-2 seconds per request:
- Estimated backfill time: **4-6 hours**
- Strategy: Run `scripts/backfill.py` overnight on first setup. Cache all raw JSON. After initial backfill, only pull new games incrementally (2-3 games per day, ~30 seconds).
- Pre-scraped datasets available as fallback: `DomSamangy/NBA_Shots_04_25` and `DomSamangy/NBA_Play_Types_12_25` on GitHub.

### Error Handling

- **Data pull failures**: Log failed requests with endpoint + params. Retry 3x with exponential backoff. If still failing, skip and flag in report as "partial data — [endpoint] unavailable."
- **Claude API failures**: Retry 2x. If down, generate a stats-only report without natural language synthesis (structured JSON → template-rendered HTML).
- **Stale data detection**: Before publishing, verify the game data timestamp matches the expected game. If data is >24 hours old for a "today" game, halt and warn.
- **Logging**: Python `logging` module to `logs/` directory. One log per run. Print summary at end: endpoints hit, failures, report generated Y/N.

### Testing Strategy

- **Unit tests for statistical computations**: garbage time filter, Bayesian shrinkage, Shannon entropy, z-score calculations. Each gets 2-3 known-answer test cases.
- **Integration test**: Pull one known historical game (e.g., 2024 Finals Game 1), run the full pipeline, verify output contains expected sections and reasonable numbers.
- **Validation against Cleaning the Glass**: For garbage time filter, compare our filtered stats against CTG's published numbers for a sample of teams. Tolerance: within 1% on OffRtg/DefRtg.
- **Clutch classifier validation**: Compare our season-level play-type distribution against Synergy's published distribution. Each type should be within 3 percentage points.
- **No tests for Claude output quality** — this is validated by human review of the first 5-10 reports.

### Endpoint Criticality

| Endpoint | Criticality | Fallback |
|----------|-------------|----------|
| `PlayByPlayV3` | **Critical** — everything depends on it | `cdn.nba.com` live PBP feed, `pbpstats` |
| `SynergyPlayTypes` | **High** — playbook builder needs it | Pre-scraped data from DomSamangy repos |
| `ShotChartDetail` | **High** — shot zone analysis | `pbpstats` shot data |
| `LeagueSeasonMatchups` | **Medium** — matchup analysis | Degrade gracefully, skip matchup section |
| `LeagueDashLineups` | **Medium** — lineup analysis | `pbpstats` lineup data |
| `LeagueDashPtStats` | **Low** — tracking stats are supplemental | Skip tracking metrics, use PBP-derived stats |
| `BoxScoreSummaryV2` (Officials) | **Low** — ref analysis is Phase 4 | Scrape Basketball Reference |

### Twitter Posting

Manual copy-paste for V1. No Twitter API integration. The value is in the content, not the automation. Revisit automation if posting cadence exceeds 1-2 posts per game day.

### PlayByPlayV3 vs V2

This spec uses **PlayByPlayV3** exclusively. V2 is deprecated and returns empty JSON. All event type references use V3's `actionType`/`subType` string fields, not V2's integer `EVENTMSGTYPE` codes. Where the spec references `EVENTMSGTYPE` codes for clarity (e.g., timeout = type 9), these are conceptual — the actual implementation parses V3's string-based action types.

### Whisper Model Choice

Use **Whisper medium** for development (fits in ~5GB VRAM, runs on M-series Macs). Upgrade to **large-v3** only if transcription quality on basketball commentary is insufficient. For CPU-only environments, use **Whisper small** and accept lower accuracy — commentary mining is supplemental, not critical path.
