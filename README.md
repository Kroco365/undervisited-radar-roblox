# Undervisited Radar — Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for the make.fun bounty **"Undervisited Radar: Rank the Next Roblox
Breakout"** — a program that reads one snapshot of Roblox game records and
ranks the games under 25,000 visits most likely to pass 100,000 visits within
the next 30 days.

## How it works

Two independent signals, blended by rank (2:1 in favour of the projection):

1. **Projection forecaster.** Each game's last 7 days are winsorized against
   their own median (so one viral day cannot fake a trend), a log-linear
   slope is fitted, shrunk 60% toward flat, and the recent level is
   extrapolated 30 days out. Games whose projected total clears 100,000 score
   high. New launches with under 3 days of history are pushed down hard —
   one or two days say almost nothing about the next 30 — and a last day that
   dwarfs the rest of the window costs extra. Staying power (favorites share,
   session length) adds a small bonus.
2. **Logistic model** on 15 per-game and platform features (momentum, growth
   slopes, favorites share, session length, age, history coverage, spike
   ratios, headroom, and three platform-wide drift features), fitted on the
   12 public practice snapshots. Weights are shipped as constants in
   `main.py`.

The blended ranking takes the top few by week kind — 3 on a quiet week, 7 on
a normal week, 10 on a viral week — where the kind is read from platform-wide
drift (last-3-days vs first-3-days visits and the share of growing games).
When the platform is shrinking and almost nothing is growing, the answer is
the empty list: on a week where nothing breaks out any pick scores 0 while
the empty list scores 1.

## Usage

```sh
python3 main.py /input/<id>.in /output/<id>.out
```

With no arguments it reads the single `*.in` file under `/input` and writes
`/output/<id>.out`. Pure standard library, deterministic (identical bytes on
repeat runs), no network, ~50 ms per snapshot — far inside the 2 s cap.

## Dev grade

Checked locally with the kit's own checker on all 13 public examples:

| example | score | bar | result |
|---------|-------|-----|--------|
| ex1     | 1.000 | 1.0 | pass   |
| p01     | 0.235 | 0.4 | fail   |
| p02     | 0.412 | 0.4 | pass   |
| p03     | 0.765 | 0.4 | pass   |
| p04     | 0.500 | 0.4 | pass   |
| p05     | 0.359 | 0.4 | fail   |
| p06     | 0.491 | 0.4 | pass   |
| p07     | 0.565 | 0.4 | pass   |
| p08     | 0.931 | 0.4 | pass   |
| p09     | 0.660 | 0.4 | pass   |
| p10     | 1.000 | 0.4 | pass   |
| p11     | 1.000 | 0.4 | pass   |
| p12     | 1.000 | 0.4 | pass   |

**Total: 84 / 100 dev points** (10 of 12 practice weeks pass at the 0.4 bar,
plus the brief example). The blend was validated leave-one-snapshot-out at
80/96 on the practice weeks, so the ranking generalizes rather than
memorizing the practice set. Official `grade-local` (process driver) agrees:
84/100, 11 of 13 tests passed, L1 regrade reproduced byte for byte.
