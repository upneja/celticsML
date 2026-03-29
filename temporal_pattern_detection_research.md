# CelticsML: Temporal Pattern Detection — Implementation Research

## 1. Specific Metrics Trackable as Time Series

### 1A. Shot Distribution Shifts by Granular Zone

**Data Source**: `nba_api` `ShotChartDetail` endpoint

The `ShotChartDetail` endpoint returns per-shot data with these zone fields:
- `SHOT_ZONE_BASIC`: Restricted Area, In The Paint (Non-RA), Mid-Range, Left Corner 3, Right Corner 3, Above the Break 3, Backcourt
- `SHOT_ZONE_AREA`: Center(C), Left Side(L), Right Side(R), Left Side Center(LC), Right Side Center(RC), Back Court(BC)
- `SHOT_ZONE_RANGE`: Less Than 8 ft, 8-16 ft, 16-24 ft, 24+ ft
- `LOC_X`, `LOC_Y`: Exact coordinates

**What to track as time series (per game or rolling 3-game window):**
- % of shots from each `SHOT_ZONE_BASIC` category (7 zones = 7 parallel time series)
- Left Corner 3 vs Right Corner 3 ratio (asymmetry index)
- Restricted Area attempt rate (measures paint aggressiveness)
- Mid-range rate (the stat everyone watches for strategic shifts)
- Shot distribution entropy (Shannon entropy across zones — higher = more balanced, lower = more focused)

**Implementation**: Query `ShotChartDetail` per game, group by `SHOT_ZONE_BASIC`, compute percentages. Track as game-indexed time series.

### 1B. Play-Type Frequency Shifts (Via Synergy Data)

**Data Source**: `nba_api` `SynergyPlayTypes` endpoint

This is the highest-value data source for strategy detection. The endpoint returns team-level and player-level data for 11 play types:

| Play Type | What It Captures |
|---|---|
| Isolation | 1-on-1, broken play conversions |
| Transition | Fast break, unsettled defense |
| PRBallHandler | Pick-and-roll ball handler finishes |
| PRRollman | Pick-and-roll roll/pop man finishes |
| Postup | Back-to-basket, face-up post |
| Spotup | Catch-and-shoot without screen |
| Handoff | Dribble handoffs, pitch plays |
| Cut | Backdoor, UCLA, flex cuts |
| OffScreen | Pin-downs, flare screens, elevators |
| OffRebound | Putbacks, tip-ins |
| Misc | Deflections, inbounds, other |

**Fields returned per play type**: `POSS_PCT` (frequency), `PPP` (points per possession), `EFG_PCT`, `TOV_POSS_PCT`, `SCORE_POSS_PCT`, `POSS` (total possessions), `FG_PCT`

**CRITICAL LIMITATION**: The Synergy endpoint provides season-level aggregates (or season-type level: Regular Season, Playoffs). It does NOT provide game-by-game breakdowns. To get temporal resolution, you need to either:
1. Query at intervals during the season and compute deltas (e.g., query after game 10, game 20, etc., and back-calculate per-window values)
2. Use the `LastNGames` parameter if available in other endpoints to create rolling windows
3. Supplement with `pbpstats` for game-level possession data

### 1C. Lineup Rotation Timing Patterns

**Data Source**: `nba_api` `PlayByPlayV2` (EVENTMSGTYPE=8 for substitutions)

Track from play-by-play substitution events:
- **First substitution time**: When does each starter first sit? Track game-to-game.
- **Stagger percentage**: What % of minutes do the top 2 players play WITHOUT each other? (Formula: minutes_apart / total_minutes_either_plays)
- **Lineup stint lengths**: Average minutes per stint for each 5-man unit
- **Number of unique lineups per game**: A proxy for rotation tightness (playoff rotations get shorter)
- **Bench unit entry time**: When does the "full bench" unit first appear?

The `NBASubstitutionPatterns` GitHub project (github.com/alexwainger/NBASubstitutionPatterns) demonstrates visualizing per-minute on-court probability matrices going back to 2012-13.

**Implementation**: Parse EVENTMSGTYPE=8 events from PlayByPlayV2, reconstruct who-is-on-court at each moment, compute stint data per game.

### 1D. Pace in Specific Game Situations

**Data Source**: `nba_api` `PlayByPlayV2` + derived possession timing

Recent research ("Inner pace: A dynamic exploration and analysis of basketball game pace," PMC 2025) found:
- **Start of quarters**: Lowest proportion of slow-paced possessions (teams push early)
- **End of quarters**: High-frequency possessions increase due to urgency
- **Fourth quarter**: Predicted slow-paced possession duration approaches 40% (leading teams intentionally slow down)
- **After timeouts**: Taking a timeout lowers successful possession probability by 5.7 percentage points (from a 16,839-game study)

**Trackable situational pace metrics:**
- Possessions per minute in first 3 minutes of each quarter
- Average possession length after timeouts vs before
- Pace in "clutch" time (last 5 min, margin <= 5) — available via `nba_api` clutch stats endpoints
- Pace differential: team's pace vs opponent's pace (who is controlling tempo?)

### 1E. Tracking-Based Metrics (Aggregated)

**Data Source**: `nba_api` `LeagueDashPtStats` endpoint with `PtMeasureType` parameter

Available tracking stat categories (team and player level):
- **SpeedDistance**: AVG_SPEED, AVG_SPEED_OFF, AVG_SPEED_DEF, DIST_MILES, DIST_MILES_OFF, DIST_MILES_DEF
- **Drives**: DRIVES, DRIVE_FGM, DRIVE_FGA, DRIVE_PTS, DRIVE_PASSES
- **Passing**: PASSES_MADE, PASSES_RECEIVED, AST, SECONDARY_AST, POTENTIAL_AST
- **PostTouch**: POST_TOUCHES, POST_TOUCH_PTS
- **PaintTouch**: PAINT_TOUCHES, PAINT_TOUCH_PTS
- **ElbowTouch**: ELBOW_TOUCHES, ELBOW_TOUCH_PTS
- **CatchShoot**: CATCH_SHOOT_FGM, CATCH_SHOOT_FGA
- **PullUpShot**: PULL_UP_FGM, PULL_UP_FGA
- **Defense**: DEF_RIM_FGM, DEF_RIM_FGA (rim protection stats)
- **Possessions**: TOUCHES, TIME_OF_POSS, AVG_DRIB_PER_TOUCH

**High-value time series from tracking data:**
- Drives per game (measures aggressiveness shift)
- Average dribbles per touch (measures ball movement vs isolation tendency)
- Time of possession per touch (longer = more ISO, shorter = more ball movement)
- Catch-and-shoot frequency vs pull-up frequency (measures offensive style)
- Paint touches per game (measures interior focus)
- Defensive rim FG% allowed (measures rim protection effectiveness)

### 1F. PnR Coverage Type Inference

**Can we infer drop vs hedge vs switch from play-by-play?**

**Short answer: Not directly from text play-by-play.** PnR coverage type requires spatial data (where the screener's defender positions relative to the ball handler). The play-by-play text descriptions don't contain this information.

**What we CAN infer indirectly:**
1. **From tracking data**: DEF_RIM_FGA and DEF_RIM_FGM (high rim protection stats correlate with drop coverage). If a team's center has high rim deterrence but opponents hit more mid-range pull-ups, that's a drop coverage signature.
2. **From shot distribution against**: If opponents are hitting a lot of mid-range pull-ups off PnR, the defense is likely playing drop. If opponents get layups, the defense is likely hedging/trapping and getting beaten.
3. **From Synergy defensive play-type data**: `SynergyPlayTypes` with `TypeGrouping='Defensive'` shows how often a team DEFENDS each play type and at what efficiency. Rising PPP against on PRBallHandler suggests coverage is being exploited.

**Proxy metrics for PnR coverage shifts:**
- Opponent mid-range FGA rate off PnR (drop coverage signature)
- Opponent paint FGA off PnR (switch/hedge failure signature)
- Center's rim deterrence stats changing over time

---

## 2. Play Type Classification from Free Play-by-Play Data

### 2A. What the Play-by-Play Data Actually Contains

`PlayByPlayV2` returns per-event rows with:
- `EVENTMSGTYPE`: 1=Made FG, 2=Missed FG, 3=Free Throw, 4=Rebound, 5=Turnover, 6=Foul, 7=Violation, 8=Substitution, 9=Timeout, 10=Jump Ball, 12=Period Start, 13=Period End
- `EVENTMSGACTIONTYPE`: Sub-category (e.g., layup type, 3PT jump shot, hook shot)
- `HOMEDESCRIPTION` / `VISITORDESCRIPTION` / `NEUTRALDESCRIPTION`: Text descriptions
- `PLAYER1_ID`, `PLAYER2_ID`, `PLAYER3_ID`: Players involved
- `PCTIMESTRING`: Time remaining in period
- `WCTIMESTRING`: Wall clock time

### 2B. What Can Be Classified from Play-by-Play (Without Tracking Data)

**Transition possessions — PARTIALLY DETECTABLE:**
- Heuristic: If a possession starts (after opponent turnover/made basket) and ends within ~7-8 seconds of game clock, it's likely transition
- Better heuristic using `pbpstats`: Possessions starting with `OffLiveBallTurnover` that end quickly are almost certainly transition
- LIMITATION: Synergy defines transition by "unsettled defense," not shot clock time, so this is an approximation

**Isolation — WEAKLY DETECTABLE:**
- Heuristic: Long possession (15+ seconds used), no assist on made basket, shot by a single player who also had the preceding dribble action
- From tracking: High dribbles-per-touch on the possession
- Very noisy — broken plays also look like isolation

**Post-ups — PARTIALLY DETECTABLE:**
- Text descriptions sometimes mention "post up" or specific post moves (hook shot, fade away from close range)
- `EVENTMSGACTIONTYPE` sub-codes include hook shots, fade-aways, turnaround jumpers

**Cuts — DETECTABLE when assisted:**
- Assisted layups/dunks where the finisher doesn't appear in previous dribble events suggest cuts
- Alley-oops are a strong signal

**Pick-and-Roll — NOT RELIABLY DETECTABLE from text PBP alone:**
- No screen events in standard play-by-play
- Would require tracking data or video

### 2C. The Better Path: Use Synergy Data Directly

Rather than trying to re-classify play types from raw PBP (which Synergy does with proprietary video analysis achieving "stunning accuracy"), use the freely available Synergy endpoints:

1. **`nba_api.SynergyPlayTypes`** — Team and player play-type breakdowns
2. **`pbpstats`** — Possession-level data with start types and detailed shot/rebound breakdowns per zone
3. **NBA.com play type pages** — `nba.com/stats/teams/ball-handler`, `/isolation`, `/transition`, etc.

**The `DomSamangy/NBA_Play_Types_12_25` GitHub repo** has scraped and cleaned Synergy play-type data for all 13 available seasons (2012-13 through 2024-25), which provides the temporal depth needed for trend analysis.

### 2D. Academic Work on Automated Play Classification

Key papers:
- **"Use of Machine Learning to Automate the Identification of Basketball Strategies Using Whole Team Player Tracking Data"** (MDPI Applied Sciences, 2020) — Uses spatio-temporal pattern recognition on tracking data to identify PnR plays
- **"NBA ON-BALL SCREENS: AUTOMATIC IDENTIFICATION AND ANALYSIS OF BASKETBALL PLAYS"** (Cleveland State ETD) — Automated screen detection from tracking data
- **Machine learning defensive strategy analysis** (Nature Scientific Reports, 2025) — Hybrid LSTM+CNN model classifying switch and trap defensive plays at 91.4% accuracy using player movement data

All of these require tracking/spatial data, not just text play-by-play. The consensus is clear: **play-type classification from text PBP alone is limited to rough approximations of transition and post-ups; reliable classification requires tracking data or video.**

---

## 3. Strategy Change Detector Design

### 3A. Statistical Methods

**Changepoint Detection Libraries (Python):**

| Library | Method | Best For |
|---|---|---|
| `ruptures` | PELT, Binary Segmentation, Window-based, Dynamic Programming | Offline detection of mean/variance shifts in completed time series |
| `Kats` (Meta/Facebook) | CUSUM, Bayesian Online CPD (BOCPD) | Both online and offline; CUSUM for mean shifts, BOCPD for Bayesian posterior on changepoint locations |
| `bayesian-changepoint-detection` (PyPI) | Bayesian online CPD | Lightweight Bayesian approach |

**Recommended approach for CelticsML — a layered system:**

**Layer 1: Rolling Window Comparison (Simple, Interpretable)**
```
For each metric M:
    recent_window = mean(M, last_N_games)     # e.g., N=5
    season_baseline = mean(M, all_games)
    z_score = (recent_window - season_baseline) / std(M, all_games) * sqrt(N)
    if abs(z_score) > threshold:
        flag as potential shift
```

**Layer 2: CUSUM for Persistent Shifts**
- CUSUM accumulates deviations from a target mean
- When the cumulative sum exceeds a threshold, it signals a regime change
- Better than rolling windows at detecting gradual, sustained shifts
- Use `Kats` CUSUMDetector: it finds the changepoint location AND runs a log-likelihood ratio test for statistical significance

**Layer 3: Bayesian Online Changepoint Detection**
- Computes posterior probability of a changepoint at each time step
- Returns a "run length" distribution — when the run length probability mass shifts to 0, a changepoint occurred
- Best for detecting the MOMENT a change happens, with uncertainty quantification
- Use `Kats` BOCPDDetector or the `bayesian-changepoint-detection` package

**Layer 4: Ruptures for Multi-Changepoint Detection**
- When you want to segment an entire season into strategic phases
- `ruptures.Pelt(model="rbf").fit_predict(signal, pen=penalty)` finds optimal number and location of changepoints
- Good for end-of-season retrospective analysis ("the team had 3 distinct strategic phases")

### 3B. What Threshold of Change is Actually Meaningful?

**The core problem**: NBA game-to-game variance is extremely high. Key stabilization data:

| Metric | Attempts/Possessions to Stabilize | Games (~equivalent) |
|---|---|---|
| 3-Point % | ~242 attempts (0.7 reliability) | ~25-30 games |
| Team 3PA rate | Much faster (rate, not %) | ~8-10 games |
| Offensive Rating | 1000+ possessions | ~10 games |
| Shot zone distribution | ~300-500 shots | ~15-20 games |

**Practical thresholds for CelticsML:**
- **5-game rolling window**: Good for detecting sharp changes, but HIGH false positive rate. Use only for flagging, not for confident claims.
- **10-game rolling window**: Sweet spot for team-level rate stats (3PA/game, shot zone %, play-type frequency). Changes that persist over 10 games are usually real.
- **Effect size**: A shift of >1 standard deviation (of the game-to-game distribution) sustained over 5+ games is almost certainly intentional.

**Validation approach:**
1. Detect candidate changepoint
2. Confirm persistence: Does the shift hold for 3+ games AFTER detection?
3. Cross-validate with correlated metrics: If 3PA rate dropped, did mid-range rate rise? If isolation frequency increased, did assist rate decrease?
4. Context check: Did a personnel change (trade, injury, return) coincide? If so, the change is explained and more likely real.

### 3C. Validation Framework

A detected strategy change should pass multiple tests:

1. **Statistical significance**: p < 0.05 on a two-sample test (pre-change vs post-change window)
2. **Practical significance**: Effect size (Cohen's d) > 0.5 (medium)
3. **Persistence**: Change holds for at least 5 games post-detection
4. **Coherence**: Related metrics shift in expected directions (e.g., more transition play correlates with higher pace)
5. **Narrative check**: Can be explained by coaching decisions, personnel changes, or opponent adjustments

---

## 4. Existing Tools and Research

### 4A. Open-Source Tools

| Tool | What It Does | URL |
|---|---|---|
| `nba_api` | Python client for all stats.nba.com endpoints including Synergy play types, shot charts, tracking stats, play-by-play | github.com/swar/nba_api |
| `pbpstats` | Parses NBA PBP into possessions with start types, shot zones, lineup data | github.com/dblackrun/pbpstats |
| `nba-on-court` | Fills in on-court player info for PBP events | github.com/shufinskiy/nba-on-court |
| `NBA_Play_Types_12_25` | Pre-scraped Synergy play-type data 2012-2025 | github.com/DomSamangy/NBA_Play_Types_12_25 |
| `NBA_Shots_04_25` | Shot location data 2003-2025 with zone classifications | github.com/DomSamangy/NBA_Shots_04_25 |
| `NBASubstitutionPatterns` | Substitution pattern visualization per team (2012-2020) | github.com/alexwainger/NBASubstitutionPatterns |
| `Basketball_Analytics` | Stint finder, PBP parser, various analytics notebooks | github.com/danchyy/Basketball_Analytics |
| `ruptures` | Changepoint detection library (PELT, BinSeg, Window) | github.com/deepcharles/ruptures |
| `Kats` | Meta's time series toolkit (CUSUM, BOCPD, anomaly detection) | github.com/facebookresearch/Kats |

### 4B. Key Research Papers

1. **"Machine learning-based analysis of defensive strategies in basketball using player movement data"** (Scientific Reports, 2025) — LSTM+CNN hybrid for classifying switch/trap defensive plays, 91.4% accuracy
2. **"Use of Machine Learning to Automate the Identification of Basketball Strategies Using Whole Team Player Tracking Data"** (Applied Sciences, 2020) — Automated PnR identification from tracking data
3. **"Inner pace: A dynamic exploration and analysis of basketball game pace"** (PMC, 2025) — Intra-game pace dynamics showing situational pace variation
4. **"Optimal Timeout Choices in Clutch Situations in the NBA"** (Journal of Sports Economics, 2024) — Timeout effectiveness analysis from 16,839 games
5. **"NBA Stabilization Rates and the Padding Approach"** (Kostya Medvedovsky, 2020) — Foundational work on how many samples NBA metrics need to stabilize
6. **"The Effect of Basketball Analytics Investment on NBA Team Performance"** (Journal of Sports Economics, 2025) — Quantifies analytics impact across 2009-2024

### 4C. Relevant Analytics Sites

- **pbpstats.com** — Free possession-level statistics derived from the pbpstats package
- **tracking.pbpstats.com** — Enhanced tracking statistics
- **dunksandthrees.com** — Team-level advanced stats with temporal context
- **craftednba.com** — Player role classification using play-type data
- **3stepsbasket.com** — Basketball analytics with charts and team stats

### 4D. What DOESN'T Exist Yet (The CelticsML Opportunity)

No existing public tool does the following:
1. **Automated temporal changepoint detection** on basketball strategy metrics
2. **Cross-metric coherence analysis** (detecting when multiple strategy indicators shift simultaneously)
3. **Natural language generation** of strategy shift narratives ("Over the last 6 games, X shifted from Y to Z")
4. **Predictive modeling** of strategy evolution (will a current trend continue?)

This is the gap CelticsML fills.

---

## 5. Five Tweet-Worthy Temporal Pattern Examples

### Example 1: Shot Zone Migration
> "Over the last 8 games, the Celtics have cut their mid-range attempts from 18% to 9% of all shots while increasing left corner 3s from 8% to 14%. Their offensive rating in those games: 118.2, up from 112.4 season average. The geometry of the floor is changing."

**How to detect**: Track `SHOT_ZONE_BASIC` percentages per game from `ShotChartDetail`. Run CUSUM on mid-range rate. Cross-reference with corner 3 rate and OffRtg.

### Example 2: Rotation Timing Shift
> "Joe Mazzulla has started pulling Jayson Tatum 2 minutes earlier in Q1 over the last 10 games (4:30 mark vs 6:30 mark). The result? Tatum's minutes with the bench unit are up 40%, and that bench+Tatum lineup is outscoring opponents by 11.3 per 100. Intentional stagger shift."

**How to detect**: Parse EVENTMSGTYPE=8 (substitution) events for Tatum. Track first_sub_time per game. Run changepoint detection. Cross-reference with lineup net rating data.

### Example 3: Play-Type Frequency Pivot
> "Since the All-Star break, the Celtics have quietly become the NBA's #2 transition team — up from #12. Transition frequency rose from 14.8% to 19.3% of possessions, and they're scoring 1.18 PPP in transition (league avg: 1.10). The pace is deliberate: their half-court pace actually dropped."

**How to detect**: Query `SynergyPlayTypes` at two time points (pre-ASB and post-ASB). Compare `POSS_PCT` for Transition. Cross-reference with overall pace and half-court offensive rating.

### Example 4: Defensive Scheme Adaptation
> "Opponents are attacking the Celtics' drop coverage differently. Over the last 12 games, opponent mid-range pull-ups off PnR are up 31%, and hitting at 48%. The Celtics' PnR defensive rating has fallen from 89.2 to 96.8. Teams have figured out the drop — expect a scheme adjustment."

**How to detect**: Track `SynergyPlayTypes` defensive play type for `PRBallHandler` — monitor PPP and opponent scoring frequency. Cross-reference with opponent shot zone data (rising mid-range against = drop coverage being attacked).

### Example 5: Clutch Strategy Divergence
> "In clutch time (last 5 min, margin <=5), the Celtics have gone to Jaylen Brown isolation on 34% of possessions over the last 7 close games — up from 19% season average. His clutch ISO efficiency: 1.12 PPP. The coaching staff trusts him more than Tatum in late-game ISO (Tatum: 0.87 PPP clutch ISO). This is a real strategic shift, not noise."

**How to detect**: Filter play-by-play for clutch situations (PERIOD=4, time<5:00, score margin<=5). Track isolation frequency by player. Run changepoint detection on Brown's ISO share in clutch. Validate with PPP comparison.

---

## 6. Recommended Implementation Architecture

```
Data Layer:
├── nba_api (ShotChartDetail, SynergyPlayTypes, PlayByPlayV2, LeagueDashPtStats)
├── pbpstats (possession-level data with start types)
└── Pre-scraped datasets (NBA_Play_Types_12_25, NBA_Shots_04_25)

Processing Layer:
├── Game-level metric extraction (shot zones, sub timing, pace)
├── Rolling window computation (5-game, 10-game, custom)
├── Possession classification (transition heuristic, clutch filter)
└── Time series construction (metric x game_date)

Detection Layer:
├── Layer 1: Z-score rolling window comparison (fast, interpretable)
├── Layer 2: CUSUM via Kats (persistent shift detection)
├── Layer 3: Bayesian Online CPD via Kats (real-time changepoint)
├── Layer 4: Ruptures PELT (season-level phase segmentation)
└── Cross-metric coherence checker

Validation Layer:
├── Statistical significance (two-sample test)
├── Effect size (Cohen's d > 0.5)
├── Persistence check (holds 5+ games)
├── Coherence check (related metrics align)
└── Context enrichment (injury/trade/schedule data)

Output Layer:
├── Strategy shift alerts (with confidence scores)
├── Natural language narratives
├── Visualization (before/after comparisons)
└── Trend projections
```

---

## Sources

- [nba_api GitHub Repository](https://github.com/swar/nba_api)
- [nba_api PlayByPlay Example Notebook](https://github.com/swar/nba_api/blob/master/docs/examples/PlayByPlay.ipynb)
- [nba_api SynergyPlayTypes Endpoint](https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/synergyplaytypes.md)
- [nba_api LeagueDashPtStats Endpoint](https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/leaguedashptstats.md)
- [pbpstats GitHub Repository](https://github.com/dblackrun/pbpstats)
- [pbpstats Documentation](https://pbpstats.readthedocs.io/)
- [pbpstats SQL Queries — Darryl Blackport](https://darrylblackport.com/posts/2019-07-08-pbpstats-sql-queries/)
- [NBA_Play_Types_12_25 Dataset](https://github.com/DomSamangy/NBA_Play_Types_12_25)
- [NBA_Shots_04_25 Dataset](https://github.com/DomSamangy/NBA_Shots_04_25)
- [NBASubstitutionPatterns Project](https://github.com/alexwainger/NBASubstitutionPatterns)
- [Basketball_Analytics Repository](https://github.com/danchyy/Basketball_Analytics)
- [nba-on-court Package](https://github.com/shufinskiy/nba-on-court)
- [Nylon Calculus: Understanding Synergy Play Type Data](https://fansided.com/2017/09/08/nylon-calculus-understanding-synergy-play-type-data/)
- [Nylon Calculus: Defining 23 Offensive Roles](https://fansided.com/2018/10/15/nylon-calculus-defining-23-offensive-roles-nba-play-type-data/)
- [Nylon Calculus: Staggering Stars' Playing Time](https://fansided.com/2019/01/22/nylon-calculus-stagger-stars-minutes/)
- [NBA Stabilization Rates and the Padding Approach](https://kmedved.com/2020/08/06/nba-stabilization-rates-and-the-padding-approach/)
- [Freelance Friday: When Does a Small Sample Size Stop Being Small?](https://fansided.com/2015/01/30/freelance-friday-small-sample-size-stop-small/)
- [ruptures: Change Point Detection in Python](https://github.com/deepcharles/ruptures)
- [Meta/Facebook Kats Time Series Toolkit](https://github.com/facebookresearch/Kats)
- [Kats CUSUM Detection Documentation](https://facebookresearch.github.io/Kats/api/kats.detectors.cusum_detection.html)
- [Kats BOCPD Detection Documentation](https://facebookresearch.github.io/Kats/api/kats.detectors.bocpd.html)
- [bayesian-changepoint-detection PyPI](https://pypi.org/project/bayesian-changepoint-detection/)
- [ML Analysis of Defensive Strategies — Nature Scientific Reports 2025](https://www.nature.com/articles/s41598-025-98877-1)
- [ML to Automate Basketball Strategy Identification — Applied Sciences 2020](https://www.mdpi.com/2076-3417/10/1/24)
- [Inner Pace: Dynamic Basketball Game Pace Analysis — PMC 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12068714/)
- [Optimal Timeout Choices in Clutch NBA Situations — JSPE 2024](https://journals.sagepub.com/doi/10.1177/15270025231217961)
- [Effect of Basketball Analytics Investment on NBA Performance — JSPE 2025](https://journals.sagepub.com/doi/10.1177/15270025251328264)
- [NBA On-Ball Screens: Automatic Identification — Cleveland State ETD](https://etd.ohiolink.edu/acprod/odb_etd/ws/send_file/send?accession=csu14943636475232&disposition=inline)
- [FiveThirtyEight: How the Best NBA Teams Juggle Their Lineups](https://fivethirtyeight.com/features/how-the-best-nba-teams-juggle-their-lineups/)
- [2025 MIT Sloan Sports Analytics Conference](https://www.sloansportsconference.com/conference/2025-conference)
- [hoopR: NBA Synergy Play Type Stats](https://hoopr.sportsdataverse.org/reference/nba_synergyplaytypes.html)
- [Probabilistic CUSUM for Change Point Detection](https://towardsdatascience.com/probabilistic-cusum-for-change-point-detection-121f793ab3a1/)
