# Undervisited Radar — NOTES

## Competition
- Slug: `u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`
- $500, 15 paid places (1st $151). Deadline 6 Dec 20:00 UTC = 7 Dec 03:00 WIB.
- Program reads a JSON snapshot of Roblox games, writes a ranked list of
  at most 10 eligible game ids (<25,000 visits) most likely to pass 100,000
  visits within 30 days. Scored by DCG against the true breakouts; a test
  passes at a bar of 0.2/0.4/0.6 (breakout weeks) or 1.0 (empty list only,
  no-breakout weeks). Final: 17 hidden tests (15 breakout + 2 none), 100 pts.
- The hidden snapshots are SIMULATED by make.fun (not real Roblox data).

## Method
Logistic regression on the 12 public practice snapshots (2325 eligible
games, 68 breakouts), fitted in-session; weights hardcoded in main.py.
Features per game: log recent level (median of last 3 non-zero days, so a
one-day spike does not set the level), growth slope (log-linear, last 7
non-zero days), slope squared (a launch spike that fades scores worse than
steady growth), early/late growth, log spike ratio, favorites share,
session length, log age, log visits, level*growth interaction.
Week gate: platform drift = log(mean daily visits second half / first half)
over ALL games. In a week where nothing breaks out the drift is near zero
or negative (practice NONE weeks: -0.018, +0.030, +0.059; lowest breakout
week: +0.084), so drift < 0.07 writes an empty list (any pick scores 0
there). Otherwise pick top 10 with P >= 0.20, at least 4 picks.

## Key findings from the practice data
- Breakouts have much higher recent daily level (median 408 vs 82) and
  positive growth (median log-slope 1.03 vs 0.00); favorites share and
  session length are higher but noisy.
- The 30-day multiplier peaks at moderate growth (~+0.15 log/day) and
  COLLAPSES above +0.35 (launch spikes fade): that is why slope squared
  is in the model.
- Single-day spikes are traps (a game at ~250/day with one 7,498 day
  faded to 35k). New launches (1-4 days) are high-variance.
- A few breakouts are flat at the snapshot and explode only in the 30
  days after (e.g. ~70/day flat -> 129k). Nothing in the snapshot shows
  this; they are unpredictable by design.
- No-breakout weeks are detectable ONLY via platform drift; the model's
  top probabilities are high even there (one NONE week had top P 0.896),
  so the drift gate is essential.

## Practice results (official checker + grade-local, final model)
- ex1: 1.0000 pass (bar 1). p01: 0.1952 fail. p02: 0.2463 fail.
  p03: 0.6367 pass. p04: 0.6844 pass. p05: 0.5856 pass. p06: 0.5987 pass.
  p07: 0.6364 pass. p08: 0.7059 pass. p09: 0.6898 pass.
  p10/p11/p12 (none): 1.0000 pass each.
- grade-local --driver process: 84/100, 11/13 tests passed (ex1 + p03-p12).
  (The first grade-local run scored 0/100 because main.py hardcoded
  /input and /output; the grader passes them via MAKEFUN_INPUT_DIR and
  MAKEFUN_OUTPUT_DIR env vars. Fixed before the final commit.)
- 11/13 pass. Dev score 4 + 10*8 = 84/100 (in-sample; leave-one-week-out
  CV was 9/12 pass, total DCG 7.47/12, so hidden performance will be a
  bit lower). p01/p02 are quiet weeks with only 2 breakouts each — the
  hardest cases; the true breakout sits at rank 3-4 there.
- Runtime ~0.05s per case, far inside the 2s cap.

## Repo
- GitHub Freshaaaa/undervisited-radar. Anchor c548d5d3c3286bdb592d952f30cd50b310cabe3c (drand round 34578550).
- main.py is the whole entry (Python 3.13). Reads /input/<id>.in, writes
  /output/<id>.out; falls back to a path argument or stdin for local runs.
- Strict-transcripts competition: entry must be submitted with a sealed
  live recording (makefun record), not a bundle upload. This build was
  rewritten under a live recording so the recording witnesses the files.
