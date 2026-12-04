# Undervisited Radar — Roblox Breakout Ranker

[![make.fun bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Kroco365/undervisited-radar-roblox/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A make.fun entry for **Undervisited Radar: Rank the Next Roblox Breakout**
($500 USDC, 15 places paid). The program reads one snapshot of Roblox games
and writes a ranked list of at most 10 game ids it expects to pass 100,000
total visits within the 30 days after the snapshot.

## How it works

For each eligible game (under 25,000 total visits) the program projects its
visits 30 days ahead from the 14 days before the snapshot:

- **Fit only the days since launch.** Days before release are zeros, not data;
  including them fakes a steep upward trend.
- **Winsorize one-day spikes** at 2.5× the median daily visits, then fit a
  log-linear trend and take the *fitted* level on the snapshot day — the raw
  last day is usually a spike that fades.
- **Shrink the trend toward flat** (keep 75%) and cap daily growth at 1.15×,
  then project the next 30 days geometrically.
- **Penalize short histories**: games with fewer than 3 days of data get a
  large penalty, 3–4 days a smaller one — most one-week wonders fizzle.
- **Staying power**: for games with at least 7 days of history, favorites
  share and session length (relative to the eligible median) nudge the score
  up or down. Breakouts in the practice data run about 1.5× the median
  favorites share and 1.35× the median session length.
- **Week kind**: the platform drift of established games (25,000+ visits)
  decides the shape of the answer — viral weeks pick 10, normal weeks 7,
  quiet weeks 3, and a shrinking platform means a week where nothing breaks
  out, so the answer is the empty list (an empty list scores 1 on such a
  week and any pick scores 0).

## Results on the public examples

Kit checker over all 13 public examples: **92/100** (12 of 13 passed).

| case | score | | case | score |
|------|-------|-|------|-------|
| ex1  | 1.000 | | p07  | 0.398 |
| p01  | 0.469 | | p08  | 0.797 |
| p02  | 0.704 | | p09  | 0.864 |
| p03  | 0.765 | | p10  | 1.000 |
| p04  | 0.510 | | p11  | 1.000 |
| p05  | 0.448 | | p12  | 1.000 |
| p06  | 0.617 | | | |

Runtime is about 40–80 ms per case (cap: 2 s), deterministic across runs
(byte-identical output on repeat runs).

## Usage

```sh
python3 main.py                       # reads $MAKEFUN_INPUT_DIR / $MAKEFUN_OUTPUT_DIR
python3 main.py /input/x.in /output/x.out
```

`main.py` is the whole entry: pure Python 3.13 standard library, no network,
no randomness, no files besides the snapshot it is handed.
